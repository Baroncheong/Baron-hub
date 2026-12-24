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
    assert cfg["modes"]["battery"]["label"] == ""  # default kept (shown in the chosen language)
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


# --- live sensors --------------------------------------------------------
from baron_hub import sensors

LHM = json.loads((Path(__file__).parent / "data" / "lhm_sample.json").read_text(encoding="utf-8"))


def test_flatten_lhm():
    items = sensors.flatten_lhm(LHM)
    assert [(s.hardware, s.category, s.name) for s in items] == [
        ("Intel Core CPU", "Temperatures", "CPU Core #1"),
        ("Intel Core CPU", "Temperatures", "CPU Package"),
        ("Intel Core CPU", "Powers", "CPU Package"),
        ("Mainboard / Nuvoton NCT", "Fans", "CPU Fan"),
    ]
    assert items[1].maximum == "90.0 °C"


def test_cpu_temp_prefers_package_and_ignores_power():
    items = sensors.flatten_lhm(LHM)
    assert sensors.cpu_temp(items) == 63.0
    only_cores = [s for s in items if s.name != "CPU Package"]
    assert sensors.cpu_temp(only_cores) == 61.0
    assert sensors.cpu_temp([]) is None


def test_read_lhm_unreachable_returns_none():
    assert sensors.read_lhm("http://127.0.0.1:9/data.json", timeout=0.3) is None


def test_parse_gpu_full():
    out = sensors.parse_gpu_full(
        "NVIDIA GeForce RTX Laptop GPU, 55, 12 %, 600 MiB, 8188 MiB, 20.10 W, 115.00 W, 1200 MHz, 8000 MHz, [N/A], P5\n")
    assert out["name"].startswith("NVIDIA") and out["utilization.gpu"] == "12 %"
    assert "fan.speed" not in out and out["pstate"] == "P5"
    assert sensors.parse_gpu_full("1, 2") == {}


def test_collector_runs():
    live = sensors.Collector("http://127.0.0.1:9/data.json").collect()
    assert live.cpu_cores and live.ram[1] > 0 and live.uptime_s > 0
    # The built-in reader works where the process is admin on Windows (CI
    # runners are); elsewhere, with no LibreHardwareMonitor server, no sensors.
    if live.sensor_source == "builtin":
        assert live.lhm and all(s.hardware and s.value for s in live.lhm)
    else:
        assert live.sensor_source is None and live.lhm is None


# --- v1.1: languages, icons, graphs -----------------------------------------
def test_every_string_has_all_languages():
    import re
    from baron_hub import i18n
    from baron_hub.i18n_hans import HANS
    assert set(HANS) == set(i18n.STRINGS), "run tools/make_hans.py"
    for key, (hant, en) in i18n.STRINGS.items():
        assert hant and en, key
        assert set(re.findall(r"\{(\w+)\}", hant)) == set(re.findall(r"\{(\w+)\}", en)), key


def test_every_key_used_by_the_window_exists():
    import re
    from pathlib import Path
    from baron_hub import i18n
    src = (Path(__file__).parents[1] / "baron_hub" / "app.py").read_text(encoding="utf-8")
    used = set(re.findall(r'\bt\("([a-z_]+\.[a-zA-Z_.]+)"', src))
    assert used and not used - set(i18n.STRINGS)


def test_translate_and_switch_language():
    from baron_hub import i18n
    try:
        i18n.set_language("en")
        assert i18n.t("time.hm", h=1, m=5) == "1 h 5 min"
        i18n.set_language("zh_Hans")
        assert i18n.t("mode.battery") == "省电模式"
        i18n.set_language("zh_Hant")
        assert i18n.t("mode.battery") == "慳電模式"
        assert i18n.t("no.such.key") == "no.such.key"
    finally:
        i18n.set_language("zh_Hant")


def test_language_from_windows_tag():
    from baron_hub.winapi import language_from_tag
    assert language_from_tag("zh-TW") == "zh_Hant"
    assert language_from_tag("zh-HK") == "zh_Hant"
    assert language_from_tag("zh-CN") == "zh_Hans"
    assert language_from_tag("zh-Hans-SG") == "zh_Hans"
    assert language_from_tag("en-GB") == "en"
    assert language_from_tag("") == "en"


def test_logo_and_icons(tmp_path):
    from PIL import Image
    from baron_hub import icons
    for n in (16, 32, 256):
        img = icons.logo(n)
        assert img.size == (n, n) and img.getpixel((n // 2, n // 4))[3] == 255
    ico = icons.write_ico(tmp_path / "x.ico")
    assert Image.open(ico).format == "ICO"
    for name in icons.SHAPES:
        assert icons.icon(name, 20, "#ff0000").getbbox()
    assert icons.tile("game", 112, 84, "#7c5cff").size == (112, 84)


def test_history_keeps_last_values():
    from baron_hub import sensors
    h = sensors.History(5)
    for i in range(7):
        live = sensors.Live(cpu_total=i, gpu={"temperature.gpu": str(40 + i), "power.draw": f"{i}.5 W"})
        live.cpu_temp = 50 + i
        h.push(live)
    assert h.series("cpu_load") == [2, 3, 4, 5, 6]
    assert h.series("gpu_temp")[-1] == 46 and h.series("gpu_power")[-1] == 6.5
    assert h.series("cpu_power") == [None] * 5


def test_cpu_power_from_sensors():
    from baron_hub import sensors
    rows = [sensors.Sensor("Intel Core CPU", "Powers", "CPU Package", "35.2 W"),
            sensors.Sensor("Intel Core CPU", "Powers", "CPU Cores", "20.0 W")]
    assert sensors.cpu_power(rows) == 35.2


def test_old_dark_theme_follows_windows_after_update(tmp_path):
    import json
    p = tmp_path / "config.json"
    p.write_text(json.dumps({"theme": "dark", "setup_done": True}), encoding="utf-8")
    assert Config(p)["theme"] == "system"
    p.write_text(json.dumps({"theme": "dark", "language": "en"}), encoding="utf-8")
    assert Config(p)["theme"] == "dark"  # chosen on purpose in the new version


def test_startup_names_and_advice():
    from baron_hub.startup import advice_for, clean_name, exe_path
    assert clean_name("GoogleChromeAutoLaunch_4E874A737D5662A34EBBEADB3A9C4A09") == "Google Chrome"
    assert clean_name("electron.app.CurseForge") == "CurseForge"
    assert clean_name("com.alicloud.smartdrive") == "Smartdrive"
    assert clean_name("RazerAppEngine") == "Razer App Engine"
    assert exe_path('"C:\\Program Files\\x\\a b.exe" --min') == "C:\\Program Files\\x\\a b.exe"
    assert exe_path("C:\\a\\b.exe -s") == "C:\\a\\b.exe"
    assert advice_for("Steam", '"C:\\Steam\\steam.exe" -silent') == "delay"
    assert advice_for("SecurityHealth", "C:\\Windows\\SecurityHealthSystray.exe") == "keep"
    assert advice_for("Mystery", "C:\\x\\thing.exe") == "other"


def test_title_bar_colour():
    from baron_hub.winapi import colorref
    assert colorref("#202020") == 0x202020
    assert colorref("#ff0080") == 0x8000FF
