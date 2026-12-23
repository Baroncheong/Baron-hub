"""Startup helper: list what runs at login, and move items to a delayed start
so Windows is usable sooner. Only touches the current user's own entries
(HKCU Run key and the user's Startup folder), so no admin rights needed.
"""

from __future__ import annotations

import os
import subprocess
import sys
import time
from dataclasses import dataclass
from pathlib import Path

from baron_hub import APP_NAME, winapi

RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"

if winapi.IS_WINDOWS:
    import winreg


@dataclass
class StartupItem:
    name: str
    command: str
    kind: str  # "run" (HKCU Run), "run_machine" (HKLM Run, read only), "folder"
    movable: bool


def startup_folder() -> Path:
    return Path(os.path.expandvars(r"%APPDATA%\Microsoft\Windows\Start Menu\Programs\Startup"))


def parked_folder() -> Path:
    from baron_hub.config import config_dir
    p = config_dir() / "delayed_shortcuts"
    p.mkdir(exist_ok=True)
    return p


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


def list_items() -> list[StartupItem]:
    if not winapi.IS_WINDOWS:
        return []
    items = _read_run(winreg.HKEY_CURRENT_USER, "run")
    items += _read_run(winreg.HKEY_LOCAL_MACHINE, "run_machine")
    folder = startup_folder()
    if folder.is_dir():
        for f in sorted(folder.iterdir()):
            if f.suffix.lower() in (".lnk", ".url", ".exe", ".bat", ".cmd"):
                items.append(StartupItem(f.stem, str(f), "folder", True))
    return items


def delay_item(item: StartupItem, cfg) -> None:
    """Remove the item from normal startup and add it to Baron Hub's delayed list."""
    entry = {"name": item.name, "kind": item.kind}
    if item.kind == "run":
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY, 0, winreg.KEY_SET_VALUE) as key:
            winreg.DeleteValue(key, item.name)
        entry["command"] = item.command
    elif item.kind == "folder":
        dest = parked_folder() / Path(item.command).name
        Path(item.command).replace(dest)
        entry["command"] = str(dest)
    else:
        raise ValueError("呢個項目屬於全機（HKLM），要用工作管理員停用")
    cfg["delayed_startup"] = cfg["delayed_startup"] + [entry]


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
