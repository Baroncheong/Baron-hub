"""One-click modes: power mode + refresh rate + close/open programs."""

from __future__ import annotations

import os

import psutil

from baron_hub import winapi

POWER_LABELS = {
    "best_performance": "最佳效能",
    "balanced": "平衡",
    "best_efficiency": "最佳電源效率",
}


def close_programs(names: list[str]) -> list[str]:
    """Ask each matching process to exit (like closing its window). Returns
    the names actually closed."""
    wanted = {n.lower() for n in names}
    closed: list[str] = []
    if not wanted:
        return closed
    for proc in psutil.process_iter(["name"]):
        name = (proc.info.get("name") or "").lower()
        if name in wanted:
            try:
                proc.terminate()
                closed.append(proc.info["name"])
            except (psutil.NoSuchProcess, psutil.AccessDenied):
                continue
    return sorted(set(closed))


def open_target(target: str) -> None:
    target = os.path.expandvars(target)
    if winapi.IS_WINDOWS:
        os.startfile(target)  # type: ignore[attr-defined]  # Windows only
    else:
        import webbrowser
        webbrowser.open(target)


def apply_mode(mode: dict) -> list[tuple[str, dict]]:
    """Apply a mode from config. Returns what happened as (event, details)
    pairs, which the window turns into text in the user's language:
    ("power", {mode, ok}), ("refresh", {display, old, new, ok}),
    ("closed", {apps}), ("opened", {target}), ("open_failed", {target, error})."""
    log: list[tuple[str, dict]] = []
    power = mode.get("power")
    if power:
        ok = winapi.set_power_mode(power)
        log.append(("power", {"mode": power, "ok": ok}))

    wanted_hz = mode.get("refresh")
    if wanted_hz:
        for disp in winapi.list_displays():
            hz = winapi.pick_refresh(disp.supported_hz, wanted_hz)
            if hz and hz != disp.hz:
                ok = winapi.set_refresh(disp.device, hz)
                log.append(("refresh", {"display": disp.device, "old": disp.hz, "new": hz, "ok": ok}))

    closed = close_programs(mode.get("close", []))
    if closed:
        log.append(("closed", {"apps": ", ".join(closed)}))

    for target in mode.get("open", []):
        try:
            open_target(target)
            log.append(("opened", {"target": target}))
        except OSError as exc:
            log.append(("open_failed", {"target": target, "error": str(exc)}))
    return log
