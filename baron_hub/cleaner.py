"""C: drive housekeeping: measure and clear caches, find big files."""

from __future__ import annotations

import heapq
import os
import shutil
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable

from baron_hub import winapi

# Files touched in the last hour are left alone, in case a program is using them.
MIN_AGE_S = 3600
# Folders a running .exe built with PyInstaller unpacks itself into.
KEEP_PREFIXES = ("_MEI",)


@dataclass
class Target:
    key: str
    label: str
    paths: list[str] = field(default_factory=list)
    needs_admin: bool = False
    special: str | None = None  # "recycle_bin"

    def resolved(self) -> list[Path]:
        return [Path(os.path.expandvars(p)) for p in self.paths if "%" not in os.path.expandvars(p)]


TARGETS = [
    Target("user_temp", "使用者暫存檔 (%TEMP%)", ["%TEMP%"]),
    Target("nvidia_cache", "NVIDIA / DirectX shader 快取", [
        "%LOCALAPPDATA%\\NVIDIA\\DXCache",
        "%LOCALAPPDATA%\\NVIDIA\\GLCache",
        "%LOCALAPPDATA%\\D3DSCache",
    ]),
    Target("crash_dumps", "程式當機記錄 (CrashDumps)", ["%LOCALAPPDATA%\\CrashDumps"]),
    Target("recycle_bin", "回收筒", special="recycle_bin"),
    Target("win_temp", "Windows 暫存檔（要管理員）", ["%SystemRoot%\\Temp"], needs_admin=True),
    Target("wu_cache", "Windows Update 下載快取（要管理員）",
           ["%SystemRoot%\\SoftwareDistribution\\Download"], needs_admin=True),
]


def human(n: float) -> str:
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if abs(n) < 1024 or unit == "TB":
            return f"{n:.0f} {unit}" if unit in ("B", "KB") else f"{n:.1f} {unit}"
        n /= 1024
    return f"{n:.1f} TB"


def folder_size(path: Path, min_age_s: float = 0) -> int:
    total = 0
    cutoff = time.time() - min_age_s
    for root, _dirs, files in os.walk(path, onerror=lambda e: None):
        for name in files:
            try:
                st = os.stat(os.path.join(root, name), follow_symlinks=False)
            except OSError:
                continue
            if st.st_mtime <= cutoff:
                total += st.st_size
    return total


def measure(target: Target) -> int:
    if target.special == "recycle_bin":
        return winapi.recycle_bin_size()
    return sum(folder_size(p, MIN_AGE_S) for p in target.resolved() if p.is_dir())


def clear_folder(path: Path, min_age_s: float = MIN_AGE_S) -> int:
    """Delete the contents of `path` (never `path` itself). Files in use or
    newer than `min_age_s` are skipped. Returns bytes freed."""
    freed = 0
    cutoff = time.time() - min_age_s
    if not path.is_dir():
        return 0
    for root, dirs, files in os.walk(path, topdown=False, onerror=lambda e: None):
        if any(part.startswith(KEEP_PREFIXES) for part in Path(root).relative_to(path).parts):
            continue
        for name in files:
            fp = os.path.join(root, name)
            try:
                st = os.stat(fp, follow_symlinks=False)
                if st.st_mtime > cutoff:
                    continue
                os.remove(fp)
                freed += st.st_size
            except OSError:
                continue
        for name in dirs:
            if name.startswith(KEEP_PREFIXES):
                continue
            dp = os.path.join(root, name)
            try:
                if os.path.islink(dp):
                    os.unlink(dp)
                else:
                    os.rmdir(dp)  # only succeeds when already empty
            except OSError:
                continue
    return freed


def clean(target: Target) -> int:
    if target.special == "recycle_bin":
        size = winapi.recycle_bin_size()
        return size if winapi.empty_recycle_bin() else 0
    return sum(clear_folder(p) for p in target.resolved())


def disk_usage(drive: str = "C:\\") -> tuple[int, int, int]:
    """(total, used, free) bytes; falls back to / off Windows."""
    path = drive if winapi.IS_WINDOWS else "/"
    u = shutil.disk_usage(path)
    return u.total, u.used, u.free


def drives(min_total: int = 1024**3) -> list[tuple[str, int, int, int]]:
    """Every fixed drive: (mount, total, used, free) bytes, C: first."""
    import psutil
    out = []
    seen = set()
    for part in psutil.disk_partitions(all=False):
        if "cdrom" in part.opts or not part.fstype or part.mountpoint in seen:
            continue
        seen.add(part.mountpoint)
        try:
            u = shutil.disk_usage(part.mountpoint)
        except OSError:
            continue
        if u.total >= min_total:
            out.append((part.mountpoint, u.total, u.used, u.free))
    return sorted(out, key=lambda d: (not d[0].upper().startswith("C"), d[0]))


SKIP_DIRS = {"node_modules", ".git", "$Recycle.Bin", "WinSxS", "System Volume Information"}


def biggest_files(root: Path, top: int = 20, min_size: int = 200 * 1024**2,
                  should_stop: Callable[[], bool] = lambda: False) -> list[tuple[int, str]]:
    """Largest files under `root`, biggest first."""
    heap: list[tuple[int, str]] = []
    for dirpath, dirnames, filenames in os.walk(root, onerror=lambda e: None):
        if should_stop():
            break
        dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS]
        for name in filenames:
            fp = os.path.join(dirpath, name)
            try:
                size = os.stat(fp, follow_symlinks=False).st_size
            except OSError:
                continue
            if size < min_size:
                continue
            if len(heap) < top:
                heapq.heappush(heap, (size, fp))
            elif size > heap[0][0]:
                heapq.heapreplace(heap, (size, fp))
    return sorted(heap, reverse=True)
