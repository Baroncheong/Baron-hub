"""Settings stored as JSON in %APPDATA%\\BaronHub\\config.json.

Every value has a default here; the file on disk only overrides what the
user changed, so new settings added in later versions appear automatically.
"""

from __future__ import annotations

import copy
import json
import os
from pathlib import Path
from typing import Any

from baron_hub import APP_NAME

DEFAULTS: dict[str, Any] = {
    "theme": "dark",
    # C: drive warning: tray notification when free space drops below this.
    "low_space_gb": 15,
    # Overlay
    "overlay_on_start": False,
    "overlay_alpha": 0.85,
    "overlay_position": [20, 20],
    # Auto cool-down: when the GPU stays at or above this temperature for
    # `auto_cool_seconds`, switch Windows to the balanced power mode.
    "auto_cool": False,
    "auto_cool_temp_c": 87,
    "auto_cool_seconds": 30,
    # Startup helper: seconds after login before delayed apps start,
    # and the gap between each one.
    "startup_delay_s": 60,
    "startup_gap_s": 8,
    "delayed_startup": [],  # [{"name", "kind": "run"|"folder", "command"}]
    "modes": {
        "game": {
            "label": "打機模式",
            "icon": "🎮",
            "power": "best_performance",
            "refresh": "max",
            "close": [],
            "open": [],
        },
        "study": {
            "label": "溫書模式",
            "icon": "📚",
            "power": "balanced",
            "refresh": "max",
            "close": ["steam.exe", "EpicGamesLauncher.exe"],
            "open": [],
        },
        "battery": {
            "label": "慳電模式",
            "icon": "🔋",
            "power": "best_efficiency",
            "refresh": 60,
            "close": ["steam.exe", "EpicGamesLauncher.exe"],
            "open": [],
        },
    },
    # Generic starter buttons. Your own buttons are saved in config.json
    # under %APPDATA%, never in this repository.
    "launcher": [
        {
            "group": "遊戲",
            "items": [
                {"name": "Steam", "target": "steam://open/main"},
                {"name": "Epic Games", "target": "com.epicgames.launcher://store"},
            ],
        },
        {
            "group": "網站",
            "items": [
                {"name": "Gmail", "target": "https://mail.google.com"},
                {"name": "YouTube", "target": "https://www.youtube.com"},
                {"name": "Claude", "target": "https://claude.ai"},
            ],
        },
        {
            "group": "資料夾同工具",
            "items": [
                {"name": "下載", "target": "%USERPROFILE%\\Downloads"},
                {"name": "文件", "target": "%USERPROFILE%\\Documents"},
                {"name": "桌面", "target": "%USERPROFILE%\\Desktop"},
                {"name": "工作管理員", "target": "taskmgr.exe"},
            ],
        },
    ],
}


def config_dir() -> Path:
    base = os.environ.get("APPDATA") or str(Path.home() / ".config")
    path = Path(base) / APP_NAME
    path.mkdir(parents=True, exist_ok=True)
    return path


def config_path() -> Path:
    return config_dir() / "config.json"


def merge(defaults: Any, user: Any) -> Any:
    """Deep-merge dicts; lists and scalars from `user` replace the default."""
    if isinstance(defaults, dict) and isinstance(user, dict):
        out = copy.deepcopy(defaults)
        for key, value in user.items():
            out[key] = merge(defaults.get(key), value) if key in defaults else copy.deepcopy(value)
        return out
    return copy.deepcopy(user) if user is not None else copy.deepcopy(defaults)


class Config:
    def __init__(self, path: Path | None = None):
        self.path = path or config_path()
        self.data: dict[str, Any] = copy.deepcopy(DEFAULTS)
        self.load()

    def load(self) -> None:
        if self.path.exists():
            try:
                user = json.loads(self.path.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError):
                # Keep a copy of the broken file and fall back to defaults.
                self.path.replace(self.path.with_suffix(".broken.json"))
                user = {}
            self.data = merge(DEFAULTS, user)
        else:
            self.save()

    def save(self) -> None:
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(json.dumps(self.data, ensure_ascii=False, indent=2), encoding="utf-8")
        tmp.replace(self.path)

    def __getitem__(self, key: str) -> Any:
        return self.data[key]

    def __setitem__(self, key: str, value: Any) -> None:
        self.data[key] = value
        self.save()
