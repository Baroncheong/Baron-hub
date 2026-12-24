"""Startup helper: list what runs at login, and move items to a delayed start
so Windows is usable sooner. Only touches the current user's own entries
(HKCU Run key and the user's Startup folder), so no admin rights needed.
"""

from __future__ import annotations

import functools
import os
import re
import subprocess
import sys
import time
from dataclasses import dataclass
from pathlib import Path

from baron_hub import APP_NAME, winapi
from baron_hub.i18n import t

RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"

if winapi.IS_WINDOWS:
    import winreg


APPROVED_KEY = r"Software\Microsoft\Windows\CurrentVersion\Explorer\StartupApproved"

# Words in an app's name or program file that say whether it is worth
# delaying (it only needs to be ready a minute after login) or should stay
# at login (drivers, security, input, audio, VPN).
DELAY_WORDS = (
    "steam", "epic", "riot", "battle.net", "battlenet", "origin", "eadesktop", "ea app", "ubisoft", "uplay",
    "gog", "overwolf", "curseforge", "faceit", "crosshair", "discord", "teams", "zoom", "telegram", "whatsapp",
    "wechat", "skype", "spotify", "onedrive", "dropbox", "googledrive", "google drive", "baidu",
    "alicloud", "smartdrive", "idman", "internet download", "localsend", "bluestacks", "opera", "chrome",
    "msedge", "brave", "firefox", "wallpaper", "razer", "synapse", "icue", "logi", "ghub", "obs",
    "medal", "parsec", "anydesk", "teamviewer", "adobe", "creative cloud", "notion", "slack", "itunes",
)
KEEP_WORDS = (
    "securityhealth", "defender", "windows security", "realtek", "rtkaud", "audio", "synaptics", "elan",
    "touchpad", "precision", "igfx", "intel", "nvidia", "nvcontainer", "amd", "radeon", "armoury", "asus",
    "fortinet", "forticlient", "vpn", "ctfmon", "keyboard", "bluetooth", "dolby", "nahimic", "msi",
)

STATES = ("on", "delayed", "off")


@dataclass
class StartupItem:
    name: str          # name of the registry value or shortcut (Windows' own id)
    command: str
    kind: str          # "run" (HKCU Run), "run_machine" (HKLM Run), "folder"
    movable: bool      # can be delayed (the user's own entries)
    display: str = ""  # friendly name for people
    state: str = "on"  # "on", "delayed" or "off"
    advice: str = "other"  # "delay", "keep" or "other"
    entry: dict | None = None  # the delayed_startup entry, when delayed

    @property
    def exe(self) -> str:
        return exe_path(self.command)


def exe_path(command: str) -> str:
    """The program a startup command runs."""
    cmd = os.path.expandvars(command.strip())
    if cmd.startswith('"'):
        return cmd[1:].split('"', 1)[0]
    low = cmd.lower()
    for ext in (".exe", ".lnk", ".bat", ".cmd", ".url"):
        i = low.find(ext)
        if i != -1:
            return cmd[: i + len(ext)]
    return cmd.split(" ", 1)[0]


def clean_name(name: str) -> str:
    """Turn ids like GoogleChromeAutoLaunch_4E87A4… or electron.app.CurseForge
    into something readable."""
    n = re.sub(r"[_-]?[0-9A-Fa-f]{16,}$", "", name)
    n = re.sub(r"^electron\.app\.", "", n)
    if re.match(r"^[a-z]{2,4}\.[\w-]+\.[\w.-]+$", n):  # reverse-domain id: com.alicloud.smartdrive
        n = n.split(".")[-1]
    n = n.replace("AutoLaunch", "").replace("_", " ").strip()
    n = re.sub(r"(?<=[a-z])(?=[A-Z][a-z])", " ", n) if " " not in n and len(n) >= 12 else n
    return (n[:1].upper() + n[1:]) if n else name


@functools.lru_cache(maxsize=256)
def file_description(path: str) -> str:
    """The program's own name from its version info (Windows), or ""."""
    if not winapi.IS_WINDOWS or not path.lower().endswith(".exe") or not os.path.isfile(path):
        return ""
    import ctypes
    from ctypes import wintypes
    ver = ctypes.windll.version
    size = ver.GetFileVersionInfoSizeW(path, None)
    if not size:
        return ""
    buf = ctypes.create_string_buffer(size)
    if not ver.GetFileVersionInfoW(path, 0, size, buf):
        return ""
    ptr, length = ctypes.c_void_p(), wintypes.UINT()
    if not ver.VerQueryValueW(buf, "\\VarFileInfo\\Translation", ctypes.byref(ptr), ctypes.byref(length)) or not length.value:
        langs = [(0x0409, 0x04B0)]
    else:
        arr = ctypes.cast(ptr, ctypes.POINTER(ctypes.c_ushort * 2)).contents
        langs = [(arr[0], arr[1]), (0x0409, 0x04B0)]
    for lang, cp in langs:
        for field in ("FileDescription", "ProductName"):
            q = f"\\StringFileInfo\\{lang:04x}{cp:04x}\\{field}"
            if ver.VerQueryValueW(buf, q, ctypes.byref(ptr), ctypes.byref(length)) and length.value > 1:
                text = ctypes.wstring_at(ptr, length.value - 1).strip()
                if text and len(text) < 60:
                    return text
    return ""


def friendly_name(name: str, command: str) -> str:
    return file_description(exe_path(command)) or clean_name(name)


def advice_for(name: str, command: str) -> str:
    text = f"{name} {os.path.basename(exe_path(command))} {friendly_name(name, command)}".lower()
    if any(w in text for w in KEEP_WORDS):
        return "keep"
    if any(w in text for w in DELAY_WORDS):
        return "delay"
    return "other"


def startup_folder() -> Path:
    return Path(os.path.expandvars(r"%APPDATA%\Microsoft\Windows\Start Menu\Programs\Startup"))


def parked_folder() -> Path:
    from baron_hub.config import config_dir
    p = config_dir() / "delayed_shortcuts"
    p.mkdir(exist_ok=True)
    return p


# --- on / off, the same switch Task Manager uses --------------------------
def _approved_location(item: StartupItem):
    hive = winreg.HKEY_LOCAL_MACHINE if item.kind == "run_machine" else winreg.HKEY_CURRENT_USER
    sub = "StartupFolder" if item.kind == "folder" else "Run"
    value = Path(item.command).name if item.kind == "folder" else item.name
    return hive, f"{APPROVED_KEY}\\{sub}", value


def is_disabled(item: StartupItem) -> bool:
    hive, key_path, value = _approved_location(item)
    try:
        with winreg.OpenKey(hive, key_path) as key:
            data, _ = winreg.QueryValueEx(key, value)
            return bool(data) and data[0] % 2 == 1  # odd first byte = disabled
    except OSError:
        return False


def set_enabled(item: StartupItem, enabled: bool) -> None:
    """Turn an item on or off at login, exactly like Task Manager's
    Startup tab (reversible; the entry itself stays)."""
    hive, key_path, value = _approved_location(item)
    data = (b"\x02" if enabled else b"\x03") + b"\x00" * 11
    with winreg.CreateKeyEx(hive, key_path, 0, winreg.KEY_SET_VALUE) as key:
        winreg.SetValueEx(key, value, 0, winreg.REG_BINARY, data)


def _read_run(hive, kind: str) -> list[StartupItem]:
    items = []
    try:
        with winreg.OpenKey(hive, RUN_KEY) as key:
            i = 0
            while True:
                try:
                    name, value, _ = winreg.EnumValue(key, i)
                except OSError:
                    break
                i += 1
                if name != APP_NAME:
                    items.append(StartupItem(name, str(value), kind, kind == "run"))
    except OSError:
        pass
    return items


def list_items(cfg=None) -> list[StartupItem]:
    """Everything that starts at login, plus what Baron Hub delays, each
    with a friendly name, its state and a recommendation."""
    if not winapi.IS_WINDOWS:
        return []
    items = _read_run(winreg.HKEY_CURRENT_USER, "run")
    items += _read_run(winreg.HKEY_LOCAL_MACHINE, "run_machine")
    folder = startup_folder()
    if folder.is_dir():
        for f in sorted(folder.iterdir()):
            if f.suffix.lower() in (".lnk", ".url", ".exe", ".bat", ".cmd"):
                items.append(StartupItem(f.stem, str(f), "folder", True))
    for item in items:
        item.state = "off" if is_disabled(item) else "on"
    for entry in (cfg["delayed_startup"] if cfg is not None else []):
        items.append(StartupItem(entry["name"], entry["command"], entry["kind"], True, state="delayed", entry=entry))
    for item in items:
        item.display = entry_display(item)
        item.advice = advice_for(item.name, item.command)
    return items


def entry_display(item: StartupItem) -> str:
    if item.entry and item.entry.get("display"):
        return item.entry["display"]
    return friendly_name(item.name, item.command)


def set_state(item: StartupItem, state: str, cfg) -> None:
    """Move an item between "on", "delayed" and "off". Every step can be undone."""
    if state == item.state:
        return
    if item.kind == "run_machine" and state == "delayed":
        raise ValueError(t("startup.machine_cant_delay"))
    if item.state == "delayed":
        restore_item(item.entry, cfg)
        item.kind = item.entry["kind"]
        item.command = startup_folder_path(item) if item.kind == "folder" else item.command
        item.entry, item.state = None, "on"
        set_enabled(item, True)
    elif item.state == "off":
        set_enabled(item, True)
        item.state = "on"
    if state == "off":
        set_enabled(item, False)
    elif state == "delayed":
        item.entry = delay_item(item, cfg)
    item.state = state


def startup_folder_path(item: StartupItem) -> str:
    return str(startup_folder() / Path(item.command).name)


def delay_item(item: StartupItem, cfg) -> dict:
    """Remove the item from normal startup and add it to Baron Hub's delayed list."""
    entry = {"name": item.name, "kind": item.kind, "display": item.display or item.name}
    if item.kind == "run":
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY, 0, winreg.KEY_SET_VALUE) as key:
            winreg.DeleteValue(key, item.name)
        entry["command"] = item.command
    elif item.kind == "folder":
        dest = parked_folder() / Path(item.command).name
        Path(item.command).replace(dest)
        entry["command"] = str(dest)
    else:
        raise ValueError(t("startup.machine_cant_delay"))
    cfg["delayed_startup"] = cfg["delayed_startup"] + [entry]
    return entry


def restore_item(entry: dict, cfg) -> None:
    """Put a delayed item back into normal Windows startup."""
    if entry["kind"] == "run":
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY, 0, winreg.KEY_SET_VALUE) as key:
            winreg.SetValueEx(key, entry["name"], 0, winreg.REG_SZ, entry["command"])
    else:
        src = Path(entry["command"])
        if src.exists():
            src.replace(startup_folder() / src.name)
    cfg["delayed_startup"] = [e for e in cfg["delayed_startup"] if e != entry]


def launch_entry(entry: dict) -> None:
    if entry["kind"] == "folder":
        os.startfile(entry["command"])  # type: ignore[attr-defined]
    else:
        # Windows parses the command line itself (CreateProcess), exactly as
        # it does for the Run key, so the string is passed through unchanged.
        subprocess.Popen(os.path.expandvars(entry["command"]), close_fds=True)


def run_delayed(cfg, should_stop=lambda: False) -> list[str]:
    """Called in a background thread when Baron Hub starts with Windows."""
    log = []
    deadline = time.time() + cfg["startup_delay_s"]
    while time.time() < deadline:
        if should_stop():
            return log
        time.sleep(1)
    for entry in cfg["delayed_startup"]:
        try:
            launch_entry(entry)
            log.append(f"已啟動 {entry['name']}")
        except OSError as exc:
            log.append(f"啟動唔到 {entry['name']}：{exc}")
        time.sleep(cfg["startup_gap_s"])
    return log


# --- Baron Hub's own autostart -------------------------------------------

def self_command() -> str:
    if getattr(sys, "frozen", False):
        return f'"{sys.executable}" --startup'
    pythonw = Path(sys.executable).with_name("pythonw.exe")
    exe = pythonw if pythonw.exists() else Path(sys.executable)
    return f'"{exe}" -m baron_hub --startup'


TASK_NAME = "BaronHub"


def _schtasks(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run(["schtasks", *args], capture_output=True, text=True,
                          creationflags=winapi.CREATE_NO_WINDOW)


def admin_task_enabled() -> bool:
    """Baron Hub starts at login with admin rights through a scheduled task
    (so there is no UAC prompt every time)."""
    return winapi.IS_WINDOWS and _schtasks("/query", "/tn", TASK_NAME).returncode == 0


def set_admin_task(enabled: bool) -> bool:
    """Needs Baron Hub to be running as admin. True on success."""
    if not winapi.IS_WINDOWS:
        return False
    if not enabled:
        return _schtasks("/delete", "/tn", TASK_NAME, "/f").returncode == 0 or not admin_task_enabled()
    res = _schtasks("/create", "/tn", TASK_NAME, "/tr", self_command(), "/sc", "onlogon",
                    "/rl", "highest", "/delay", "0000:10", "/f")
    return res.returncode == 0


def autostart_enabled() -> bool:
    if not winapi.IS_WINDOWS:
        return False
    if admin_task_enabled():
        return True
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY) as key:
            winreg.QueryValueEx(key, APP_NAME)
            return True
    except OSError:
        return False


def set_autostart(enabled: bool) -> None:
    if not winapi.IS_WINDOWS:
        return
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY, 0, winreg.KEY_SET_VALUE) as key:
        if enabled:
            winreg.SetValueEx(key, APP_NAME, 0, winreg.REG_SZ, self_command())
        else:
            try:
                winreg.DeleteValue(key, APP_NAME)
            except OSError:
                pass
