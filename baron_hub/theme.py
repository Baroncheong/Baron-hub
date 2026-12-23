"""Colours and fonts in the style of Windows 11 settings.

Each colour is a (light, dark) pair; customtkinter picks the right one for
the current appearance, which follows Windows unless the user picks one.
"""

from __future__ import annotations

import customtkinter as ctk

from baron_hub import winapi

BG = ("#f3f3f3", "#202020")          # window and side menu
PANEL = ("#f9f9f9", "#272727")       # page area
CARD = ("#ffffff", "#2f2f2f")
CARD_HOVER = ("#f5f5f5", "#353535")
BORDER = ("#e5e5e5", "#3a3a3a")
NAV_SEL = ("#e9e9e9", "#2d2d2d")
NAV_HOVER = ("#ececec", "#2a2a2a")
TEXT = ("#1b1b1b", "#f2f2f2")
SUBTEXT = ("#5c5c5c", "#b4b4b4")
FAINT = ("#8a8a8a", "#8c8c8c")
ACCENT = ("#005fb8", "#5aa9ff")      # titles, selection, links
BUTTON = ("#005fb8", "#4cc2ff")      # main buttons
BUTTON_HOVER = ("#1a6fc1", "#47b1e8")
BUTTON_TEXT = ("#ffffff", "#000000")
OK = ("#0f7b0f", "#6ccb5f")
WARN = ("#9d5d00", "#fce100")
BAD = ("#c42b1c", "#ff99a4")
GRID = ("#e6e6e6", "#383838")

# Chart line colours: the same in both themes, chosen to read on either.
CPU_LINE = "#ff8a3d"
GPU_LINE = "#2fb4e0"

FONTS = {
    "zh_Hant": "Microsoft JhengHei UI",
    "zh_Hans": "Microsoft YaHei UI",
    "en": "Segoe UI",
}
FALLBACK_FONT = "Noto Sans CJK TC"
MONO = "Consolas" if winapi.IS_WINDOWS else "DejaVu Sans Mono"

_family = FALLBACK_FONT


def set_language(lang: str) -> None:
    global _family
    _family = FONTS.get(lang, FONTS["en"]) if winapi.IS_WINDOWS else FALLBACK_FONT


def font(size: int = 14, weight: str = "normal") -> ctk.CTkFont:
    return ctk.CTkFont(family=_family, size=size, weight=weight)


def mono(size: int = 13) -> ctk.CTkFont:
    return ctk.CTkFont(family=MONO, size=size)


def pick(pair) -> str:
    """The colour for the current appearance (for plain Tk widgets)."""
    if isinstance(pair, str):
        return pair
    return pair[1] if ctk.get_appearance_mode() == "Dark" else pair[0]


def level(value: float | None, warn: float, bad: float):
    if value is None:
        return FAINT
    return BAD if value >= bad else WARN if value >= warn else OK
