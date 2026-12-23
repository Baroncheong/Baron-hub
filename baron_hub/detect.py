"""First-run auto-detection: find well-known apps in the Start menu, the
user's standard folders, displays and GPU, and turn them into settings."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from baron_hub import monitor, winapi

# (shortcut name contains, button name, group, process to close in study/battery mode)
KNOWN_APPS = [
    ("steam", "Steam", "遊戲", "steam.exe"),
    ("epic games launcher", "Epic Games", "遊戲", "EpicGamesLauncher.exe"),
    ("battle.net", "Battle.net", "遊戲", "Battle.net.exe"),
    ("ea app", "EA app", "遊戲", "EADesktop.exe"),
    ("ubisoft connect", "Ubisoft Connect", "遊戲", "upc.exe"),
    ("riot client", "Riot Client", "遊戲", "RiotClientServices.exe"),
    ("xbox", "Xbox", "遊戲", None),
    ("discord", "Discord", "通訊", None),
    ("whatsapp", "WhatsApp", "通訊", None),
    ("telegram", "Telegram", "通訊", None),
    ("zoom", "Zoom", "通訊", None),
    ("microsoft teams", "Teams", "通訊", None),
    ("google chrome", "Chrome", "工具", None),
    ("firefox", "Firefox", "工具", None),
    ("microsoft edge", "Edge", "工具", None),
    ("visual studio code", "VS Code", "工具", None),
    ("claude", "Claude", "工具", None),
    ("notion", "Notion", "工具", None),
    ("obs studio", "OBS Studio", "工具", None),
    ("spotify", "Spotify", "工具", None),
    ("word", "Word", "Office", None),
    ("excel", "Excel", "Office", None),
    ("powerpoint", "PowerPoint", "Office", None),
    ("onenote", "OneNote", "Office", None),
    ("autodesk fusion", "Fusion", "工程", None),
    ("solidworks", "SolidWorks", "工程", None),
    ("matlab", "MATLAB", "工程", None),
    ("armoury crate", "Armoury Crate", "系統", None),
    ("nvidia app", "NVIDIA App", "系統", None),
    ("forticlient", "FortiClient VPN", "系統", None),
]

GROUP_ORDER = ["遊戲", "通訊", "工具", "Office", "工程", "系統", "資料夾", "網站"]
SKIP_WORDS = ("uninstall", "解除安裝", "readme", "help", "manual", "website", "update")


@dataclass
class Found:
    name: str
    group: str
    target: str
    process: str | None = None


def start_menu_dirs() -> list[Path]:
    dirs = [
        os.path.expandvars(r"%ProgramData%\Microsoft\Windows\Start Menu\Programs"),
        os.path.expandvars(r"%APPDATA%\Microsoft\Windows\Start Menu\Programs"),
    ]
    return [Path(d) for d in dirs if "%" not in d and Path(d).is_dir()]


def find_apps(dirs: list[Path] | None = None) -> list[Found]:
    """Match Start-menu shortcuts against KNOWN_APPS. Shortest matching name
    wins, so "Steam" beats "Steam Support Center"."""
    shortcuts: list[Path] = []
    for d in dirs if dirs is not None else start_menu_dirs():
        shortcuts += [p for p in d.rglob("*") if p.suffix.lower() in (".lnk", ".url")]
    found: list[Found] = []
    for key, name, group, process in KNOWN_APPS:
        matches = [p for p in shortcuts
                   if _matches(p.stem.lower(), key) and not any(w in p.stem.lower() for w in SKIP_WORDS)]
        if matches:
            best = min(matches, key=lambda p: (len(p.stem), str(p)))
            found.append(Found(name, group, str(best), process))
    return found


def _matches(stem: str, key: str) -> bool:
    if " " in key or "." in key:
        return key in stem
    return key in stem.replace("-", " ").split()  # whole word, so "word" ≠ "wordpad"


def find_folders(home: Path | None = None) -> list[Found]:
    home = home or Path.home()
    out = []
    for sub, name in [("Downloads", "下載"), ("Documents", "文件"), ("Desktop", "桌面"),
                      ("Pictures", "相片"), ("Videos", "影片")]:
        if (home / sub).is_dir():
            out.append(Found(name, "資料夾", str(home / sub)))
    return out


def parse_lines(text: str, group: str) -> list[Found]:
    """Lines like 'Name | target' or just 'target' (name taken from it)."""
    out = []
    for line in text.splitlines():
        line = line.strip()
        if not line:
            continue
        if "|" in line:
            name, target = (part.strip() for part in line.split("|", 1))
        else:
            target = line
            name = target.rstrip("\\/").split("://")[-1].split("/")[0].removeprefix("www.")
            name = name.rsplit("\\", 1)[-1] or target
        if group == "網站" and "://" not in target:
            target = "https://" + target
        if target:
            out.append(Found(name or target, group, target))
    return out


def build_launcher(items: list[Found]) -> list[dict]:
    groups: dict[str, list[dict]] = {}
    for f in items:
        groups.setdefault(f.group, []).append({"name": f.name, "target": f.target})
    order = GROUP_ORDER + [g for g in groups if g not in GROUP_ORDER]
    return [{"group": g, "items": groups[g]} for g in order if g in groups]


def apply_to_config(cfg, items: list[Found], close_game_launchers: bool) -> None:
    cfg.data["launcher"] = build_launcher(items)
    if close_game_launchers:
        procs = [f.process for f in items if f.process]
        for key in ("study", "battery"):
            cfg.data["modes"][key]["close"] = procs
    cfg.data["setup_done"] = True
    cfg.save()


def describe_hardware() -> list[str]:
    lines = []
    for d in winapi.list_displays():
        rates = "/".join(str(r) for r in d.supported_hz if r > 1)
        lines.append(f"螢幕 {d.device.split('.')[-1].strip(chr(92))}：{d.width}×{d.height}，而家 {d.hz}Hz（支援 {rates}）")
    g = monitor.gpu_stats()
    lines.append("NVIDIA 顯卡：有（浮窗會顯示 GPU 溫度）" if g.temp_c is not None or monitor._nvsmi
                 else "NVIDIA 顯卡：搵唔到 nvidia-smi，浮窗唔顯示 GPU")
    batt = monitor.psutil.sensors_battery() if hasattr(monitor.psutil, "sensors_battery") else None
    lines.append("電池：有" if batt else "電池：冇（桌面電腦？）")
    return lines
