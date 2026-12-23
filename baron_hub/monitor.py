"""Live system numbers for the overlay and the tray."""

from __future__ import annotations

import shutil
import subprocess
from dataclasses import dataclass

import psutil

from baron_hub import cleaner, winapi

NVSMI_QUERY = "temperature.gpu,utilization.gpu,memory.used,memory.total,power.draw"


@dataclass
class GpuStats:
    temp_c: float | None = None
    util_pct: float | None = None
    mem_used_mb: float | None = None
    mem_total_mb: float | None = None
    power_w: float | None = None


@dataclass
class Snapshot:
    cpu_pct: float
    ram_pct: float
    ram_used_gb: float
    c_free_gb: float
    c_used_pct: float
    battery_pct: float | None
    plugged_in: bool | None
    gpu: GpuStats
    drives: list = None  # [(mount, total, used, free)] bytes, every fixed drive


def _num(text: str) -> float | None:
    try:
        return float(text.strip())
    except ValueError:  # "[N/A]", "[Not Supported]"
        return None


def parse_nvidia_smi(output: str) -> GpuStats:
    line = output.strip().splitlines()[0] if output.strip() else ""
    parts = [p for p in line.split(",")]
    if len(parts) < 5:
        return GpuStats()
    return GpuStats(*(_num(p) for p in parts[:5]))


_nvsmi = shutil.which("nvidia-smi")


def gpu_stats() -> GpuStats:
    if not _nvsmi:
        return GpuStats()
    try:
        res = subprocess.run(
            [_nvsmi, f"--query-gpu={NVSMI_QUERY}", "--format=csv,noheader,nounits"],
            capture_output=True, text=True, timeout=3,
            creationflags=winapi.CREATE_NO_WINDOW if winapi.IS_WINDOWS else 0,
        )
    except (OSError, subprocess.TimeoutExpired):
        return GpuStats()
    return parse_nvidia_smi(res.stdout) if res.returncode == 0 else GpuStats()


def snapshot(with_gpu: bool = True) -> Snapshot:
    vm = psutil.virtual_memory()
    total, used, free = cleaner.disk_usage()
    batt = psutil.sensors_battery() if hasattr(psutil, "sensors_battery") else None
    return Snapshot(
        cpu_pct=psutil.cpu_percent(interval=None),
        ram_pct=vm.percent,
        ram_used_gb=vm.used / 1024**3,
        c_free_gb=free / 1024**3,
        c_used_pct=used / total * 100 if total else 0,
        battery_pct=batt.percent if batt else None,
        plugged_in=batt.power_plugged if batt else None,
        gpu=gpu_stats() if with_gpu else GpuStats(),
        drives=cleaner.drives(),
    )
