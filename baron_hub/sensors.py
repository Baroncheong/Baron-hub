"""Everything for the live info page and its graphs.

CPU temperature, fan speed and CPU power come from LibreHardwareMonitorLib,
built in (see hwlib.py), or from LibreHardwareMonitor's web server when the
built-in reader can't run. Everything else comes from psutil and nvidia-smi.
"""

from __future__ import annotations

import json
import shutil
import subprocess
import time
import urllib.request
from collections import deque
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


def cpu_power(sensors: list[Sensor]) -> float | None:
    powers = [s for s in sensors if s.category.lower().startswith("power")
              and any(w in s.hardware.lower() for w in CPU_WORDS)]
    for wanted in ("cpu package", "package"):
        for s in powers:
            if s.name.lower() == wanted and s.number() is not None:
                return s.number()
    return None


def first_number(text: str | None) -> float | None:
    try:
        return float(str(text).split()[0].replace("%", ""))
    except (ValueError, IndexError, TypeError):
        return None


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
    battery: tuple[float, bool, int | None] | None = None  # %, plugged in, seconds left
    uptime_s: int = 0
    process_count: int = 0
    top: list[tuple[str, float, float]] = field(default_factory=list)  # name, cpu %, RAM MB
    gpu: dict[str, str] = field(default_factory=dict)
    lhm: list[Sensor] | None = None
    sensor_source: str | None = None  # "builtin", "lhm" or None
    cpu_temp: float | None = None
    cpu_power: float | None = None

    @property
    def gpu_temp(self) -> float | None:
        return first_number(self.gpu.get("temperature.gpu"))

    @property
    def gpu_util(self) -> float | None:
        return first_number(self.gpu.get("utilization.gpu"))

    @property
    def gpu_power(self) -> float | None:
        return first_number(self.gpu.get("power.draw"))


class History:
    """The last few minutes of each graphed value, one point per sample."""

    KEYS = ("cpu_temp", "gpu_temp", "cpu_load", "gpu_load", "cpu_power", "gpu_power")

    def __init__(self, length: int = 300):
        self.length = length
        self.data = {k: deque([None] * length, maxlen=length) for k in self.KEYS}

    def push(self, live: "Live") -> None:
        values = {"cpu_temp": live.cpu_temp, "gpu_temp": live.gpu_temp, "cpu_load": live.cpu_total,
                  "gpu_load": live.gpu_util, "cpu_power": live.cpu_power, "gpu_power": live.gpu_power}
        for k, v in values.items():
            self.data[k].append(v)

    def series(self, key: str) -> list[float | None]:
        return list(self.data[key])


class Collector:
    def __init__(self, lhm_url: str = LHM_URL):
        self.lhm_url = lhm_url
        from baron_hub.hwlib import HardwareLib
        self.hwlib = HardwareLib()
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

    def read_sensors(self, live: Live) -> None:
        rows = self.hwlib.read()
        if rows:
            live.sensor_source = "builtin"
        else:
            rows = read_lhm(self.lhm_url, timeout=0.5)
            live.sensor_source = "lhm" if rows else None
        live.lhm = rows
        if rows:
            live.cpu_temp = cpu_temp(rows)
            live.cpu_power = cpu_power(rows)

    def quick(self) -> Live:
        """CPU, RAM, GPU and temperatures only: for the overlay and the
        home page graphs."""
        live = Live()
        live.cpu_total = psutil.cpu_percent()
        vm = psutil.virtual_memory()
        live.ram = (vm.used / 1024**3, vm.total / 1024**3, vm.percent)
        live.gpu = gpu_full()
        self.read_sensors(live)
        return live

    def collect(self, with_lhm: bool = True) -> Live:
        live = Live()
        live.cpu_cores = psutil.cpu_percent(percpu=True)
        live.cpu_total = sum(live.cpu_cores) / len(live.cpu_cores) if live.cpu_cores else 0
        freq = psutil.cpu_freq()
        live.cpu_mhz = freq.current if freq else None
        live.cpu_count = f"{psutil.cpu_count(logical=False)} / {psutil.cpu_count()}"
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
            secs = batt.secsleft
            live.battery = (batt.percent, bool(batt.power_plugged),
                            secs if isinstance(secs, int) and secs > 0 and secs < 10**7 else None)
        live.uptime_s = int(time.time() - psutil.boot_time())
        live.process_count = len(psutil.pids())
        live.top = self._top()
        live.gpu = gpu_full()
        if with_lhm:
            self.read_sensors(live)
        return live
