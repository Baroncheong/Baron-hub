"""Everything for the live info page.

Windows doesn't let normal programs read CPU temperature, fan speed or CPU
power: that needs a kernel driver. Rather than ship one, Baron Hub reads
them from LibreHardwareMonitor (free, open source) when it is running with
its "Remote web server" on. Everything else comes from psutil and nvidia-smi.
"""

from __future__ import annotations

import json
import shutil
import subprocess
import time
import urllib.request
from dataclasses import dataclass, field

import psutil

from baron_hub import winapi

LHM_URL = "http://127.0.0.1:8085/data.json"
NVSMI_FULL = ("name,temperature.gpu,utilization.gpu,memory.used,memory.total,power.draw,"
              "power.limit,clocks.gr,clocks.mem,fan.speed,pstate")


# --------------------------------------------------------------------------
# LibreHardwareMonitor
# --------------------------------------------------------------------------
@dataclass
class Sensor:
    hardware: str
    category: str  # "Temperatures", "Fans", "Powers", "Clocks", "Load", ...
    name: str
    value: str
    minimum: str = ""
    maximum: str = ""

    def number(self) -> float | None:
        try:
            return float(self.value.split()[0].replace(",", "."))
        except (ValueError, IndexError):
            return None


def flatten_lhm(tree: dict) -> list[Sensor]:
    """Turn LibreHardwareMonitor's nested data.json into a flat list.
    Tree: root > computer > hardware (> sub-hardware) > category > sensor."""
    out: list[Sensor] = []

    def walk(node: dict, path: list[str]) -> None:
        children = node.get("Children") or []
        if children:
            for child in children:
                walk(child, path + [str(node.get("Text", ""))])
            return
        value = str(node.get("Value") or "").strip()
        # path = [root, computer, hardware, (sub-hardware,) category]
        if value and len(path) >= 4:
            out.append(Sensor(" / ".join(path[2:-1]), path[-1], str(node.get("Text", "")), value,
                              str(node.get("Min") or ""), str(node.get("Max") or "")))

    walk(tree, [])
    return out


def read_lhm(url: str = LHM_URL, timeout: float = 1.0) -> list[Sensor] | None:
    """None when LibreHardwareMonitor's web server isn't reachable."""
    try:
        with urllib.request.urlopen(url, timeout=timeout) as resp:
            return flatten_lhm(json.loads(resp.read().decode("utf-8", "replace")))
    except (OSError, ValueError):
        return None


CPU_WORDS = ("cpu", "intel", "amd", "ryzen", "core")
PACKAGE_NAMES = ("cpu package", "package", "core (tctl/tdie)", "tctl", "core max", "core average")


def cpu_temp(sensors: list[Sensor]) -> float | None:
    temps = [s for s in sensors if s.category.lower().startswith("temperature")
             and any(w in s.hardware.lower() for w in CPU_WORDS)]
    for wanted in PACKAGE_NAMES:
        for s in temps:
            if s.name.lower() == wanted and s.number() is not None:
                return s.number()
    nums = [s.number() for s in temps if s.number() is not None]
    return max(nums) if nums else None


# --------------------------------------------------------------------------
# nvidia-smi (full)
# --------------------------------------------------------------------------
_nvsmi = shutil.which("nvidia-smi")


def gpu_full() -> dict[str, str]:
    if not _nvsmi:
        return {}
    try:
        res = subprocess.run([_nvsmi, f"--query-gpu={NVSMI_FULL}", "--format=csv,noheader"],
                             capture_output=True, text=True, timeout=3,
                             creationflags=winapi.CREATE_NO_WINDOW if winapi.IS_WINDOWS else 0)
    except (OSError, subprocess.TimeoutExpired):
        return {}
    return parse_gpu_full(res.stdout) if res.returncode == 0 else {}


def parse_gpu_full(output: str) -> dict[str, str]:
    line = output.strip().splitlines()[0] if output.strip() else ""
    parts = [p.strip() for p in line.split(",")]
    keys = NVSMI_FULL.split(",")
    if len(parts) != len(keys):
        return {}
    return {k: v for k, v in zip(keys, parts) if v and "N/A" not in v and "Not Supported" not in v}


# --------------------------------------------------------------------------
# psutil: rates need two samples, so keep the previous one
# --------------------------------------------------------------------------
@dataclass
class Live:
    cpu_total: float = 0.0
    cpu_cores: list[float] = field(default_factory=list)
    cpu_mhz: float | None = None
    cpu_count: str = ""
    ram: tuple[float, float, float] = (0, 0, 0)  # used GB, total GB, %
    swap: tuple[float, float] = (0, 0)  # used GB, %
    disks: list[tuple[str, float, float, float]] = field(default_factory=list)  # mount, used, total GB, %
    disk_read_mb_s: float = 0.0
    disk_write_mb_s: float = 0.0
    net_down_kb_s: float = 0.0
    net_up_kb_s: float = 0.0
    battery: str = ""
    uptime: str = ""
    process_count: int = 0
    top: list[tuple[str, float, float]] = field(default_factory=list)  # name, cpu %, RAM MB
    gpu: dict[str, str] = field(default_factory=dict)
    lhm: list[Sensor] | None = None
    cpu_temp: float | None = None


class Collector:
    def __init__(self, lhm_url: str = LHM_URL):
        self.lhm_url = lhm_url
        self._t = time.monotonic()
        self._disk = psutil.disk_io_counters()
        self._net = psutil.net_io_counters()
        self._procs: dict[int, psutil.Process] = {}
        psutil.cpu_percent(percpu=True)

    def _rates(self) -> tuple[float, float, float, float]:
        now = time.monotonic()
        dt = max(now - self._t, 0.1)
        disk, net = psutil.disk_io_counters(), psutil.net_io_counters()
        r = w = d = u = 0.0
        if disk and self._disk:
            r = (disk.read_bytes - self._disk.read_bytes) / dt / 1024**2
            w = (disk.write_bytes - self._disk.write_bytes) / dt / 1024**2
        if net and self._net:
            d = (net.bytes_recv - self._net.bytes_recv) / dt / 1024
            u = (net.bytes_sent - self._net.bytes_sent) / dt / 1024
        self._t, self._disk, self._net = now, disk, net
        return max(r, 0), max(w, 0), max(d, 0), max(u, 0)

    def _top(self, n: int = 6) -> list[tuple[str, float, float]]:
        """Busiest processes. CPU % needs the same Process object across
        calls, so they are kept between samples."""
        alive: dict[int, psutil.Process] = {}
        rows = []
        cores = psutil.cpu_count() or 1
        for p in psutil.process_iter(["name", "memory_info"]):
            proc = self._procs.get(p.pid, p)
            try:
                cpu = proc.cpu_percent(None) / cores
            except (psutil.NoSuchProcess, psutil.AccessDenied):
                continue
            alive[p.pid] = proc
            name = p.info.get("name") or "?"
            if p.pid == 0 or "idle" in name.lower():
                continue
            mem = p.info.get("memory_info")
            rows.append((name, cpu, mem.rss / 1024**2 if mem else 0.0))
        self._procs = alive
        return sorted(rows, key=lambda r: (r[1], r[2]), reverse=True)[:n]

    def collect(self, with_lhm: bool = True) -> Live:
        live = Live()
        live.cpu_cores = psutil.cpu_percent(percpu=True)
        live.cpu_total = sum(live.cpu_cores) / len(live.cpu_cores) if live.cpu_cores else 0
        freq = psutil.cpu_freq()
        live.cpu_mhz = freq.current if freq else None
        live.cpu_count = f"{psutil.cpu_count(logical=False)} 核 / {psutil.cpu_count()} 線程"
        vm, sw = psutil.virtual_memory(), psutil.swap_memory()
        live.ram = (vm.used / 1024**3, vm.total / 1024**3, vm.percent)
        live.swap = (sw.used / 1024**3, sw.percent)
        for part in psutil.disk_partitions(all=False):
            if "cdrom" in part.opts or not part.fstype:
                continue
            try:
                u = psutil.disk_usage(part.mountpoint)
            except OSError:
                continue
            if u.total < 1024**3:  # skip tiny system/virtual mounts
                continue
            live.disks.append((part.mountpoint, u.used / 1024**3, u.total / 1024**3, u.percent))
        live.disk_read_mb_s, live.disk_write_mb_s, live.net_down_kb_s, live.net_up_kb_s = self._rates()
        batt = psutil.sensors_battery() if hasattr(psutil, "sensors_battery") else None
        if batt:
            if batt.power_plugged:
                live.battery = f"{batt.percent:.0f}%，插住電"
            elif batt.secsleft not in (psutil.POWER_TIME_UNLIMITED, psutil.POWER_TIME_UNKNOWN) and batt.secsleft > 0:
                live.battery = f"{batt.percent:.0f}%，大約仲用得 {batt.secsleft // 3600} 粒 {batt.secsleft % 3600 // 60} 分"
            else:
                live.battery = f"{batt.percent:.0f}%，用緊電池"
        up = int(time.time() - psutil.boot_time())
        live.uptime = f"{up // 86400} 日 {up % 86400 // 3600} 粒 {up % 3600 // 60} 分"
        live.process_count = len(psutil.pids())
        live.top = self._top()
        live.gpu = gpu_full()
        if with_lhm:
            live.lhm = read_lhm(self.lhm_url)
            live.cpu_temp = cpu_temp(live.lhm) if live.lhm else None
        return live
