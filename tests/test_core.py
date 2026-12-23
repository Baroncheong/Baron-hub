import json
import os
import time

from baron_hub import cleaner, monitor, winapi
from baron_hub.config import DEFAULTS, Config, merge


def test_merge_keeps_new_defaults_and_user_values():
    out = merge({"a": 1, "b": {"c": 2, "d": 3}, "l": [1]}, {"b": {"c": 9}, "l": [5, 6], "x": 1})
    assert out == {"a": 1, "b": {"c": 9, "d": 3}, "l": [5, 6], "x": 1}


def test_config_roundtrip_and_broken_file(tmp_path):
    path = tmp_path / "config.json"
    cfg = Config(path)
    assert path.exists() and cfg["low_space_gb"] == DEFAULTS["low_space_gb"]
    cfg["low_space_gb"] = 30
    assert json.loads(path.read_text(encoding="utf-8"))["low_space_gb"] == 30
    assert Config(path)["low_space_gb"] == 30
    path.write_text("{not json", encoding="utf-8")
    assert Config(path)["low_space_gb"] == DEFAULTS["low_space_gb"]
    assert (tmp_path / "config.broken.json").exists()


def test_pick_refresh():
    rates = [60, 120, 144, 165]
    assert winapi.pick_refresh(rates, "max") == 165
    assert winapi.pick_refresh(rates, "min") == 60
    assert winapi.pick_refresh(rates, 144) == 144
    assert winapi.pick_refresh(rates, 100) == 60
    assert winapi.pick_refresh(rates, 30) == 60
    assert winapi.pick_refresh([], "max") is None
    assert winapi.pick_refresh(rates, "fast") is None


def test_guid_roundtrip():
    for g in winapi.POWER_MODES.values():
        assert str(winapi.GUID.from_str(g)) == g


def test_parse_nvidia_smi():
    g = monitor.parse_nvidia_smi("52, 7, 512, 8188, 14.31\n")
    assert (g.temp_c, g.util_pct, g.mem_used_mb, g.mem_total_mb, g.power_w) == (52, 7, 512, 8188, 14.31)
    g = monitor.parse_nvidia_smi("45, 0, 300, 8188, [N/A]")
    assert g.temp_c == 45 and g.power_w is None
    assert monitor.parse_nvidia_smi("").temp_c is None


def _make(path, size, age_s=0):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b"x" * size)
    t = time.time() - age_s
    os.utime(path, (t, t))


def test_clear_folder_skips_recent_and_running_app_files(tmp_path):
    old, new = 7200, 0
    _make(tmp_path / "a.tmp", 100, old)
    _make(tmp_path / "sub" / "b.tmp", 200, old)
    _make(tmp_path / "fresh.tmp", 50, new)
    _make(tmp_path / "_MEI12345" / "python.dll", 300, old)
    assert cleaner.folder_size(tmp_path, cleaner.MIN_AGE_S) == 600
    freed = cleaner.clear_folder(tmp_path)
    assert freed == 300
    assert not (tmp_path / "a.tmp").exists()
    assert not (tmp_path / "sub").exists()
    assert (tmp_path / "fresh.tmp").exists()
    assert (tmp_path / "_MEI12345" / "python.dll").exists()
    assert tmp_path.exists()


def test_biggest_files(tmp_path):
    for i, size in enumerate([10, 500, 300, 50]):
        _make(tmp_path / f"d{i}" / f"f{i}.bin", size)
    _make(tmp_path / "node_modules" / "huge.bin", 1000)
    found = cleaner.biggest_files(tmp_path, top=2, min_size=40)
    assert [s for s, _ in found] == [500, 300]


def test_human():
    assert cleaner.human(512) == "512 B"
    assert cleaner.human(1536 * 1024**2) == "1.5 GB"


def test_snapshot_runs():
    s = monitor.snapshot(with_gpu=False)
    assert 0 <= s.ram_pct <= 100 and s.c_free_gb > 0
