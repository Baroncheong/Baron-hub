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


# --- shell / setup -------------------------------------------------------
from pathlib import Path

import pytest

from baron_hub import detect

EXAMPLE = Path(__file__).resolve().parent.parent / "examples" / "baron-hub.settings.example.json"


def test_shell_has_no_personal_defaults(tmp_path):
    cfg = Config(tmp_path / "c.json")
    assert cfg.first_run and cfg["launcher"] == [] and not cfg["setup_done"]
    assert all(m["close"] == [] for m in cfg["modes"].values())
    assert not Config(tmp_path / "c.json").first_run


def test_import_example_file(tmp_path):
    cfg = Config(tmp_path / "c.json")
    cfg.import_file(EXAMPLE)
    assert cfg["setup_done"] and cfg["launcher"][0]["group"] == "遊戲"
    assert cfg["modes"]["battery"]["refresh"] == 60
    assert cfg["modes"]["battery"]["label"] == "慳電模式"  # default kept
    out = tmp_path / "out.json"
    cfg.export_file(out)
    Config(tmp_path / "d.json").import_file(out)


@pytest.mark.parametrize("bad", ['[1]', '{"launcher": {}}', '{"launcher": [{"group": "x"}]}',
                                 '{"launcher": [{"group": "x", "items": [{"name": "a"}]}]}', "{nope"])
def test_import_rejects_bad_files(tmp_path, bad):
    f = tmp_path / "bad.json"
    f.write_text(bad, encoding="utf-8")
    cfg = Config(tmp_path / "c.json")
    with pytest.raises(ValueError):
        cfg.import_file(f)
    assert cfg["launcher"] == []


def test_find_apps_from_start_menu(tmp_path):
    for name in ["Steam.lnk", "Steam Support Center.url", "Uninstall Steam.lnk", "Discord.lnk",
                 "WordPad.lnk", "Word.lnk", "Spotify - uninstall.lnk"]:
        (tmp_path / "Programs" / "x").mkdir(parents=True, exist_ok=True)
        (tmp_path / "Programs" / "x" / name).write_text("")
    found = {f.name: f for f in detect.find_apps([tmp_path / "Programs"])}
    assert set(found) == {"Steam", "Discord", "Word"}
    assert found["Steam"].target.endswith("Steam.lnk") and found["Steam"].process == "steam.exe"


def test_parse_lines_and_build_launcher(tmp_path):
    urls = detect.parse_lines("Uni | example.ac.uk/portal\nhttps://www.youtube.com/\n\n", "網站")
    assert [(u.name, u.target) for u in urls] == [("Uni", "https://example.ac.uk/portal"),
                                                  ("youtube.com", "https://www.youtube.com/")]
    paths = detect.parse_lines("C:\\Games\\Foo\nNotes | D:\\notes", "我嘅")
    assert [(p.name, p.target) for p in paths] == [("Foo", "C:\\Games\\Foo"), ("Notes", "D:\\notes")]
    items = paths + urls + [detect.Found("Steam", "遊戲", "s.lnk", "steam.exe")]
    groups = [g["group"] for g in detect.build_launcher(items)]
    assert groups == ["遊戲", "網站", "我嘅"]
    cfg = Config(tmp_path / "c.json")
    detect.apply_to_config(cfg, items, close_game_launchers=True)
    assert cfg["modes"]["study"]["close"] == ["steam.exe"] and cfg["setup_done"]
