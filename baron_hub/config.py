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
from baron_hub.i18n import t

DEFAULTS: dict[str, Any] = {
    # "system" follows Windows; or "light" / "dark".
    "theme": "system",
    # "auto" follows the Windows display language; or "zh_Hant", "zh_Hans", "en".
    "language": "auto",
    # C: drive warning: tray notification when free space drops below this.
    "low_space_gb": 15,
    # Overlay
    "overlay_on_start": False,
    # What the window's X does: "ask" (first time), "tray" (keep running) or "quit".
    "close_action": "ask",
    "overlay_alpha": 0.85,
    "overlay_position": [20, 20],
    # LibreHardwareMonitor web server, for CPU temperature, fans and power.
    "lhm_url": "http://127.0.0.1:8085/data.json",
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
            "label": "",  # empty = the built-in name in the chosen language
            "icon": "🎮",
            "power": "best_performance",
            "refresh": "max",
            "close": [],
            "open": [],
        },
        "study": {
            "label": "",  # empty = the built-in name in the chosen language
            "icon": "📚",
            "power": "balanced",
            "refresh": "max",
            "close": [],
            "open": [],
        },
        "battery": {
            "label": "",  # empty = the built-in name in the chosen language
            "icon": "🔋",
            "power": "best_efficiency",
            "refresh": 60,
            "close": [],
            "open": [],
        },
    },
    # Empty on purpose: Baron Hub is a shell. The first-run setup fills it
    # by auto-detecting apps, or by importing a settings file.
    "launcher": [],
    "setup_done": False,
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


def validate(user: Any) -> dict[str, Any]:
    """Check an imported settings file. Raises ValueError with a readable reason."""
    if not isinstance(user, dict):
        raise ValueError(t("cfg.not_object"))
    launcher = user.get("launcher", [])
    if not isinstance(launcher, list):
        raise ValueError(t("cfg.launcher_list"))
    for g in launcher:
        if not isinstance(g, dict) or not isinstance(g.get("group"), str) or not isinstance(g.get("items"), list):
            raise ValueError(t("cfg.group_shape"))
        for item in g["items"]:
            if not isinstance(item, dict) or not item.get("name") or not item.get("target"):
                raise ValueError(t("cfg.item_shape", group=g["group"]))
    modes = user.get("modes", {})
    if not isinstance(modes, dict):
        raise ValueError(t("cfg.modes_object"))
    for key, mode in modes.items():
        if not isinstance(mode, dict):
            raise ValueError(t("cfg.mode_object", key=key))
        if key not in DEFAULTS["modes"] and not mode.get("label"):
            raise ValueError(t("cfg.mode_label", key=key))
    return user


class Config:
    def __init__(self, path: Path | None = None):
        self.path = path or config_path()
        self.data: dict[str, Any] = copy.deepcopy(DEFAULTS)
        self.first_run = not self.path.exists()
        self.load()

    def import_file(self, path: Path) -> None:
        """Replace settings with an imported file (anything it leaves out keeps its default)."""
        try:
            user = json.loads(Path(path).read_text(encoding="utf-8-sig"))
        except (OSError, json.JSONDecodeError) as exc:
            raise ValueError(t("cfg.unreadable", error=exc)) from exc
        self.data = merge(DEFAULTS, validate(user))
        self.data["setup_done"] = True
        self.save()

    def export_file(self, path: Path) -> None:
        Path(path).write_text(json.dumps(self.data, ensure_ascii=False, indent=2), encoding="utf-8")

    def load(self) -> None:
        if self.path.exists():
            try:
                user = json.loads(self.path.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError):
                # Keep a copy of the broken file and fall back to defaults.
                self.path.replace(self.path.with_suffix(".broken.json"))
                user = {}
            self.data = merge(DEFAULTS, user)
            if "language" not in user and user.get("theme") == "dark":
                # Settings from v1.0 or earlier, where dark was the only look:
                # follow Windows now, like a fresh install.
                self.data["theme"] = "system"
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
