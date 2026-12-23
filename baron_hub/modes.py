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


def apply_mode(mode: dict) -> list[str]:
    """Apply a mode from config. Returns human-readable log lines."""
    log: list[str] = []
    power = mode.get("power")
    if power:
        ok = winapi.set_power_mode(power)
        log.append(f"電源模式 → {POWER_LABELS.get(power, power)}" + ("" if ok else "（失敗）"))

    wanted_hz = mode.get("refresh")
    if wanted_hz:
        for disp in winapi.list_displays():
            hz = winapi.pick_refresh(disp.supported_hz, wanted_hz)
            if hz and hz != disp.hz:
                ok = winapi.set_refresh(disp.device, hz)
                log.append(f"{disp.device} 刷新率 {disp.hz}Hz → {hz}Hz" + ("" if ok else "（失敗）"))

    closed = close_programs(mode.get("close", []))
    if closed:
        log.append("已關閉：" + "、".join(closed))

    for target in mode.get("open", []):
        try:
            open_target(target)
            log.append(f"已開啟：{target}")
        except OSError as exc:
            log.append(f"開唔到 {target}：{exc}")
    return log
