"""Baron Hub window, floating overlay and tray icon.

Look: Windows 11 settings style (side menu with coloured icons, blue page
titles, white or dark cards), light or dark following Windows.
Language: every visible word comes from i18n.t().
"""

from __future__ import annotations

import os
import queue
import subprocess
import sys
import threading
import time
from pathlib import Path

import customtkinter as ctk
from tkinter import filedialog, messagebox

from baron_hub import __version__, cleaner, detect, hwlib, i18n, icons, modes, monitor, sensors, startup, winapi
from baron_hub import theme as T
from baron_hub.charts import LineChart
from baron_hub.config import Config, config_dir
from baron_hub.i18n import t

font = T.font
OLD_DEFAULT_LABELS = {"打機模式", "溫書模式", "慳電模式"}


def ctk_image(img, size=None) -> ctk.CTkImage:
    return ctk.CTkImage(light_image=img, dark_image=img, size=size or img.size)


def mode_label(key: str, mode: dict) -> str:
    label = mode.get("label") or ""
    if not label or label in OLD_DEFAULT_LABELS:
        return t(f"mode.{key}") if key in ("game", "study", "battery") else key
    return label


def mode_description(mode: dict) -> str:
    lines = []
    bits = []
    if mode.get("power"):
        bits.append(t(f"power.{mode['power']}"))
    if mode.get("refresh"):
        bits.append(t("mode.hz_max") if mode["refresh"] == "max" else f"{mode['refresh']} Hz")
    if bits:
        lines.append(" · ".join(bits))
    close = mode.get("close") or []
    lines.append(t("mode.closes", apps=", ".join(Path(c).stem for c in close)) if close else t("mode.closes_none"))
    if mode.get("open"):
        lines[-1] += " · " + t("mode.opens", n=len(mode["open"]))
    return "\n".join(lines)


def format_mode_log(log: list[tuple[str, dict]]) -> str:
    out = []
    for event, d in log:
        fail = "" if d.get("ok", True) else t("common.failed")
        if event == "power":
            out.append(t("log.power", mode=t(f"power.{d['mode']}")) + fail)
        elif event == "refresh":
            out.append(t("log.refresh", old=d["old"], new=d["new"]) + fail)
        elif event == "closed":
            out.append(t("log.closed", apps=d["apps"]))
        elif event == "opened":
            out.append(t("log.opened", target=d["target"]))
        elif event == "open_failed":
            out.append(t("log.open_failed", target=d["target"], error=d["error"]))
    return "; ".join(out) or t("log.nothing")


def group_label(name: str) -> str:
    key = f"group.{name}"
    return t(key) if i18n.has(key) else name


def fmt_rate(kb_s: float) -> str:
    return f"{kb_s / 1024:.1f} MB/s" if kb_s >= 1024 else f"{kb_s:.0f} KB/s"


def fmt_duration(secs: int) -> str:
    d, h, m = secs // 86400, secs % 86400 // 3600, secs % 3600 // 60
    return t("time.dhm", d=d, h=h, m=m) if d else t("time.hm", h=h, m=m)


def describe_hardware() -> list[str]:
    lines = []
    for d in winapi.list_displays():
        rates = "/".join(str(r) for r in d.supported_hz if r > 1)
        lines.append(t("hw.display", w=d.width, h=d.height, hz=d.hz, rates=rates))
    g = monitor.gpu_stats()
    lines.append(t("hw.gpu_yes") if g.temp_c is not None or monitor._nvsmi else t("hw.gpu_no"))
    batt = monitor.psutil.sensors_battery() if hasattr(monitor.psutil, "sensors_battery") else None
    lines.append(t("hw.battery_yes") if batt else t("hw.battery_no"))
    return lines


# ==========================================================================
# Building blocks
# ==========================================================================
def card(master, title: str | None = None, subtitle: str | None = None) -> ctk.CTkFrame:
    frame = ctk.CTkFrame(master, corner_radius=8, fg_color=T.CARD, border_width=1, border_color=T.BORDER)
    frame.pack(fill="x", padx=4, pady=5)
    if title:
        ctk.CTkLabel(frame, text=title, font=font(15, "bold"), text_color=T.TEXT, anchor="w").pack(
            fill="x", padx=16, pady=(12, 0 if subtitle else 6))
    if subtitle:
        ctk.CTkLabel(frame, text=subtitle, font=font(12), text_color=T.SUBTEXT, anchor="w", justify="left",
                     wraplength=700).pack(fill="x", padx=16, pady=(0, 6))
    return frame


def button(master, text: str, command, primary: bool = False, height: int = 34, **kw) -> ctk.CTkButton:
    if primary:
        style = dict(fg_color=T.BUTTON, hover_color=T.BUTTON_HOVER, text_color=T.BUTTON_TEXT)
    else:
        style = dict(fg_color=T.CARD, hover_color=T.CARD_HOVER, text_color=T.TEXT, border_width=1,
                     border_color=T.BORDER)
    style.update(kw)
    return ctk.CTkButton(master, text=text, command=command, font=font(13, "bold" if primary else "normal"),
                         corner_radius=6, height=height, **style)


def label(master, text="", size=13, colour=T.TEXT, weight="normal", **kw) -> ctk.CTkLabel:
    return ctk.CTkLabel(master, text=text, font=font(size, weight), text_color=colour, anchor="w",
                        justify="left", **kw)


def switch(master, text, command) -> ctk.CTkSwitch:
    return ctk.CTkSwitch(master, text=text, command=command, font=font(13), text_color=T.TEXT,
                         progress_color=T.BUTTON)


def bar(master, height=6) -> ctk.CTkProgressBar:
    b = ctk.CTkProgressBar(master, height=height, fg_color=T.GRID, progress_color=T.BUTTON)
    b.set(0)
    return b


# ==========================================================================
# Floating overlay
# ==========================================================================
def paint_title_bar(window) -> None:
    """Title bar in the side menu's colour, light or dark (customtkinter
    leaves it pure black or white)."""
    dark = ctk.get_appearance_mode() == "Dark"
    i = 1 if dark else 0
    winapi.style_title_bar(window, dark, T.BG[i], T.TEXT[i])


class TitleBarMixin:
    """Repaint the title bar whenever the light/dark look changes (also when
    Windows itself switches), after customtkinter has painted its own."""

    def _set_appearance_mode(self, mode_string):
        super()._set_appearance_mode(mode_string)
        self.after(60, lambda: paint_title_bar(self))


class Overlay(ctk.CTkToplevel):
    def __init__(self, app: "BaronHub"):
        super().__init__(app)
        self.app = app
        self.overrideredirect(True)
        self.attributes("-topmost", True)
        self.attributes("-alpha", app.cfg["overlay_alpha"])
        x, y = app.cfg["overlay_position"]
        self.geometry(f"+{x}+{y}")
        self.configure(fg_color="#111118")
        self.label = ctk.CTkLabel(self, text="…", font=T.mono(13), justify="left", anchor="w", text_color="#e8e8f0")
        self.label.pack(padx=10, pady=6)
        for w in (self, self.label):
            w.bind("<ButtonPress-1>", self._start_drag)
            w.bind("<B1-Motion>", self._drag)
            w.bind("<ButtonRelease-1>", self._save_pos)
            w.bind("<Button-3>", lambda e: self.app.toggle_overlay())
        self._dx = self._dy = 0

    def _start_drag(self, e):
        self._dx, self._dy = e.x_root - self.winfo_x(), e.y_root - self.winfo_y()

    def _drag(self, e):
        self.geometry(f"+{e.x_root - self._dx}+{e.y_root - self._dy}")

    def _save_pos(self, _e):
        self.app.cfg["overlay_position"] = [self.winfo_x(), self.winfo_y()]

    def show(self, snap: monitor.Snapshot, live: sensors.Live | None) -> None:
        g = snap.gpu
        temp = f"  {live.cpu_temp:.0f}°C" if live and live.cpu_temp is not None else ""
        lines = [f"CPU {snap.cpu_pct:4.0f}%{temp}   RAM {snap.ram_pct:3.0f}% ({snap.ram_used_gb:.1f}G)"]
        if g.temp_c is not None:
            lines.append(f"GPU {g.util_pct or 0:4.0f}%   {g.temp_c:.0f}°C  {g.power_w or 0:.0f}W")
        for mount, _total, _used, free in snap.drives or []:
            lines.append(t("overlay.disk", drive=mount.rstrip("\\/")[:2], gb=f"{free / 1024**3:5.0f}"))
        if snap.battery_pct is not None:
            lines.append(t("overlay.battery", pct=f"{snap.battery_pct:3.0f}") + (" ⚡" if snap.plugged_in else ""))
        self.label.configure(text="\n".join(lines))


# ==========================================================================
# First-run setup
# ==========================================================================
class CloseDialog(TitleBarMixin, ctk.CTkToplevel):
    """First click on X: keep running in the background, or close fully?"""

    def __init__(self, app: "BaronHub"):
        super().__init__(app)
        self.app = app
        self.title("Baron Hub")
        self.resizable(False, False)
        self.configure(fg_color=T.BG)
        self.transient(app)
        app.set_window_icon(self)
        label(self, t("close.question"), 16, weight="bold").pack(anchor="w", padx=20, pady=(18, 10))
        for key in ("tray", "quit"):
            row = ctk.CTkFrame(self, fg_color=T.CARD, corner_radius=8, border_width=1, border_color=T.BORDER)
            row.pack(fill="x", padx=20, pady=4)
            text = ctk.CTkFrame(row, fg_color="transparent")
            text.pack(side="left", fill="x", expand=True, padx=14, pady=10)
            label(text, t(f"close.{key}"), 14, weight="bold").pack(anchor="w")
            label(text, t(f"close.{key}.sub"), 12, T.SUBTEXT, wraplength=330).pack(anchor="w")
            button(row, t(f"close.{key}.btn"), lambda k=key: self.pick(k), primary=key == "tray").pack(side="right", padx=14)
        self.remember = ctk.CTkCheckBox(self, text=t("close.remember"), font=font(12), text_color=T.SUBTEXT,
                                        fg_color=T.BUTTON, hover_color=T.BUTTON_HOVER)
        self.remember.select()
        self.remember.pack(anchor="w", padx=20, pady=(10, 4))
        label(self, t("close.later"), 11, T.FAINT).pack(anchor="w", padx=20, pady=(0, 16))
        self.protocol("WM_DELETE_WINDOW", self.destroy)  # closing this box = cancel
        self.after(50, self._centre)
        self.grab_set()

    def _centre(self):
        self.update_idletasks()
        x = self.app.winfo_rootx() + (self.app.winfo_width() - self.winfo_width()) // 2
        y = self.app.winfo_rooty() + (self.app.winfo_height() - self.winfo_height()) // 3
        self.geometry(f"+{max(x, 0)}+{max(y, 0)}")

    def pick(self, key: str):
        if self.remember.get():
            self.app.cfg["close_action"] = key
            self.app.settings_page.sync()
        self.grab_release()
        self.destroy()
        if key == "quit":
            self.app.quit_app()
        else:
            self.app.hide_window()


class SetupWizard(TitleBarMixin, ctk.CTkToplevel):
    """Shown when there are no settings yet: import a settings file, or let
    Baron Hub detect apps and folders and type in a few extras."""

    def __init__(self, app: "BaronHub"):
        super().__init__(app)
        self.app = app
        self.title(t("wizard.window"))
        self.geometry("720x680")
        self.configure(fg_color=T.PANEL)
        app.set_window_icon(self)
        self.attributes("-topmost", True)
        self.after(300, lambda: self.attributes("-topmost", False))
        self.protocol("WM_DELETE_WINDOW", self.skip)
        self.body = ctk.CTkScrollableFrame(self, fg_color="transparent")
        self.body.pack(fill="both", expand=True, padx=16, pady=16)
        self.welcome()

    def clear(self):
        for w in self.body.winfo_children():
            w.destroy()

    def welcome(self):
        self.clear()
        top = ctk.CTkFrame(self.body, fg_color="transparent")
        top.pack(fill="x", pady=(0, 6))
        ctk.CTkLabel(top, text="", image=ctk_image(icons.logo(48))).pack(side="left", padx=(0, 12))
        label(top, t("wizard.welcome"), 26, T.ACCENT, "bold").pack(side="left")
        label(self.body, t("wizard.intro"), 14, wraplength=640).pack(fill="x", pady=(4, 16))
        for title, sub, cmd, primary in [(t("wizard.import"), t("wizard.import_sub"), self.import_file, True),
                                         (t("wizard.detect"), t("wizard.detect_sub"), self.detect, False)]:
            c = card(self.body)
            label(c, sub, 12, T.SUBTEXT, wraplength=620).pack(fill="x", padx=16, pady=(12, 6))
            button(c, title, cmd, primary=primary, height=44).pack(fill="x", padx=16, pady=(0, 14))
        button(self.body, t("wizard.later"), self.skip).pack(anchor="e", pady=(16, 0))

    def import_file(self):
        path = filedialog.askopenfilename(parent=self, title=t("settings.pick_file"),
                                          filetypes=[("JSON", "*.json"), (t("common.all_files"), "*.*")])
        if not path:
            return
        try:
            self.app.cfg.import_file(Path(path))
        except ValueError as exc:
            messagebox.showerror(t("settings.bad_file"), str(exc), parent=self)
            return
        self.finish(t("wizard.imported"))

    def detect(self):
        self.clear()
        label(self.body, t("wizard.results"), 24, T.ACCENT, "bold").pack(anchor="w")
        hw = card(self.body, t("wizard.this_pc"))
        for line in describe_hardware():
            label(hw, line).pack(fill="x", padx=16, pady=1)
        ctk.CTkFrame(hw, height=8, fg_color="transparent").pack()

        found = detect.find_apps() + detect.find_folders()
        self.choices: list[tuple[ctk.BooleanVar, detect.Found]] = []
        box = card(self.body, t("wizard.tick"))
        if not found:
            label(box, t("wizard.none_found"), colour=T.SUBTEXT).pack(anchor="w", padx=16)
        for f in found:
            var = ctk.BooleanVar(value=True)
            ctk.CTkCheckBox(box, text=f"{f.name}  ·  {group_label(f.group)}", variable=var, font=font(13),
                            text_color=T.TEXT, fg_color=T.BUTTON).pack(anchor="w", padx=16, pady=2)
            self.choices.append((var, f))
        self.close_var = ctk.BooleanVar(value=any(f.process for f in found))
        ctk.CTkCheckBox(box, text=t("wizard.close_launchers"), variable=self.close_var, font=font(13),
                        text_color=T.TEXT, fg_color=T.BUTTON).pack(anchor="w", padx=16, pady=(8, 12))

        extra = card(self.body, t("wizard.add_urls"))
        self.urls = ctk.CTkTextbox(extra, height=90, font=font(13))
        self.urls.pack(fill="x", padx=16)
        label(extra, t("wizard.add_paths"), 15, weight="bold").pack(fill="x", padx=16, pady=(10, 2))
        self.paths = ctk.CTkTextbox(extra, height=70, font=font(13))
        self.paths.pack(fill="x", padx=16, pady=(0, 14))

        row = ctk.CTkFrame(self.body, fg_color="transparent")
        row.pack(fill="x", pady=10)
        button(row, t("common.back"), self.welcome).pack(side="left")
        button(row, t("common.done"), self.save_detected, primary=True).pack(side="right")

    def save_detected(self):
        items = [f for var, f in self.choices if var.get()]
        items += detect.parse_lines(self.urls.get("1.0", "end"), "網站")
        items += detect.parse_lines(self.paths.get("1.0", "end"), "我嘅")
        detect.apply_to_config(self.app.cfg, items, self.close_var.get())
        self.finish(t("wizard.saved", n=len(items)))

    def skip(self):
        self.app.cfg["setup_done"] = True
        self.destroy()

    def finish(self, text: str):
        self.destroy()
        self.app.refresh_pages()
        self.app.show_page("launcher")
        self.app.notify(text)


# ==========================================================================
# Pages
# ==========================================================================
class Page(ctk.CTkScrollableFrame):
    key = ""

    def __init__(self, app: "BaronHub"):
        super().__init__(app.content, fg_color="transparent", scrollbar_button_color=T.GRID)
        self.app = app
        label(self, t(f"page.{self.key}.title"), 28, T.ACCENT, "bold").pack(fill="x", padx=4, pady=(8, 0))
        if i18n.has(f"page.{self.key}.sub"):
            label(self, t(f"page.{self.key}.sub"), 13, T.SUBTEXT, wraplength=720).pack(fill="x", padx=4, pady=(2, 10))
        else:
            ctk.CTkFrame(self, height=10, fg_color="transparent").pack()

    def on_show(self) -> None:
        pass


class ModeRow(ctk.CTkFrame):
    """A big clickable card: coloured picture, name, what it does."""

    def __init__(self, master, app: "BaronHub", key: str, mode: dict):
        super().__init__(master, corner_radius=8, fg_color=T.CARD, border_width=1, border_color=T.BORDER)
        self.app, self.key = app, key
        pic = icons.tile(icons.MODE_ICONS.get(key, "game"), 112, 84, icons.MODE_COLOURS.get(key, "#7c5cff"))
        img = ctk.CTkLabel(self, text="", image=ctk_image(pic))
        img.pack(side="left", padx=14, pady=14)
        text = ctk.CTkFrame(self, fg_color="transparent")
        text.pack(side="left", fill="both", expand=True, pady=14)
        title = label(text, mode_label(key, mode), 17, weight="bold")
        title.pack(fill="x")
        desc = label(text, mode_description(mode), 13, T.SUBTEXT)
        desc.pack(fill="x", pady=(4, 0))
        self.tag = label(self, "", 12, T.ACCENT)
        self.tag.pack(side="right", padx=18)
        for w in (self, img, text, title, desc, self.tag):
            w.bind("<Button-1>", lambda e: app.apply_mode(key))
            w.bind("<Enter>", lambda e: self.configure(fg_color=T.CARD_HOVER))
            w.bind("<Leave>", lambda e: self.configure(fg_color=T.CARD))
            w.configure(cursor="hand2")

    def set_active(self, on: bool):
        self.configure(border_color=T.ACCENT if on else T.BORDER, border_width=2 if on else 1)
        self.tag.configure(text=t("home.active") if on else "")


class HomePage(Page):
    key = "home"

    def __init__(self, app):
        super().__init__(app)
        self.rows: dict[str, ModeRow] = {}
        for key, mode in app.cfg["modes"].items():
            row = ModeRow(self, app, key, mode)
            row.pack(fill="x", padx=4, pady=5)
            self.rows[key] = row
        self.mode_status = label(self, "", 12, T.SUBTEXT, wraplength=720)
        self.mode_status.pack(fill="x", padx=8, pady=(2, 6))

        stats = card(self, t("home.now"))
        grid = ctk.CTkFrame(stats, fg_color="transparent")
        grid.pack(fill="x", padx=12, pady=(0, 12))
        self.tiles: dict[str, tuple[ctk.CTkLabel, ctk.CTkProgressBar]] = {}
        for i, key in enumerate(["cpu", "gpu", "ram"]):
            tile = ctk.CTkFrame(grid, corner_radius=6, fg_color=T.PANEL)
            tile.grid(row=0, column=i, padx=4, sticky="nsew")
            grid.grid_columnconfigure(i, weight=1)
            label(tile, t(f"home.tile.{key}"), 12, T.SUBTEXT).pack(anchor="w", padx=12, pady=(10, 0))
            value = label(tile, "–", 22, weight="bold")
            value.pack(anchor="w", padx=12)
            b = bar(tile)
            b.pack(fill="x", padx=12, pady=(2, 12))
            self.tiles[key] = (value, b)
        self.drive_box = ctk.CTkFrame(stats, fg_color="transparent", height=1)
        self.drive_box.pack(fill="x", padx=16, pady=(0, 12))
        self.drive_rows: dict[str, tuple[ctk.CTkLabel, ctk.CTkProgressBar]] = {}

        chart_card = card(self)
        self.chart = LineChart(chart_card, t("chart.temp"), "°C", 100, height=130, empty_text=t("chart.no_temp"))
        self.chart.pack(fill="x", padx=16, pady=12)

        quick = card(self, t("home.quick"))
        qrow = ctk.CTkFrame(quick, fg_color="transparent")
        qrow.pack(fill="x", padx=12, pady=(0, 12))
        button(qrow, t("home.overlay"), app.toggle_overlay).pack(side="left", padx=4)
        button(qrow, t("home.clean"), lambda: app.show_page("cleaner")).pack(side="left", padx=4)
        button(qrow, t("home.taskmgr"), lambda: modes.open_target("taskmgr.exe")).pack(side="left", padx=4)

    def on_show(self):
        self.mark_active()

    def mark_active(self):
        active = self.app.active_mode
        if active is None:
            power = winapi.get_power_mode()
            active = next((k for k, m in self.app.cfg["modes"].items() if m.get("power") == power), None)
        for key, row in self.rows.items():
            row.set_active(key == active)

    def update_stats(self, s: monitor.Snapshot, live: sensors.Live | None) -> None:
        def put(key, text, frac, colour):
            value, b = self.tiles[key]
            value.configure(text=text, text_color=colour)
            b.set(max(0, min(1, frac)))
            b.configure(progress_color=colour)
        cpu_extra = f" · {live.cpu_temp:.0f}°C" if live and live.cpu_temp is not None else ""
        put("cpu", f"{s.cpu_pct:.0f}%{cpu_extra}", s.cpu_pct / 100, T.level(s.cpu_pct, 70, 90))
        gt = s.gpu.temp_c
        put("gpu", f"{gt:.0f}°C" if gt is not None else t("home.gpu_sleep"), (gt or 0) / 100, T.level(gt, 75, 85))
        put("ram", f"{s.ram_pct:.0f}%", s.ram_pct / 100, T.level(s.ram_pct, 75, 90))
        fill_drive_rows(self.drive_box, self.drive_rows, s.drives or [])

    def update_chart(self, h: sensors.History):
        self.chart.set([("CPU", T.CPU_LINE, h.series("cpu_temp")), ("GPU", T.GPU_LINE, h.series("gpu_temp"))])


LHM_CATEGORY_ORDER = ["Temperatures", "Fans", "Powers", "Clocks", "Voltages", "Load", "Data", "Throughput"]


def format_sensors(items: list[sensors.Sensor]) -> str:
    lines: list[str] = []
    by_hw: dict[str, list[sensors.Sensor]] = {}
    for s in items:
        by_hw.setdefault(s.hardware, []).append(s)
    rank = {c: i for i, c in enumerate(LHM_CATEGORY_ORDER)}
    for hw, rows in by_hw.items():
        lines.append(f"■ {hw}")
        for s in sorted(rows, key=lambda r: rank.get(r.category, 99)):
            extra = f"   ({s.minimum} – {s.maximum})" if s.maximum else ""
            lines.append(f"   {s.category[:12]:<12} {s.name[:30]:<30} {s.value:>12}{extra}")
        lines.append("")
    return "\n".join(lines)


class LivePage(Page):
    key = "live"

    def __init__(self, app):
        super().__init__(app)
        # Why CPU temperature is missing, and the fix, when it is.
        self.banner = card(self)
        self.banner_text = label(self.banner, "", 13, wraplength=700)
        self.banner_text.pack(fill="x", padx=16, pady=(12, 6))
        brow = ctk.CTkFrame(self.banner, fg_color="transparent", height=1)
        brow.pack(fill="x", padx=12, pady=(0, 10))
        self.admin_btn = button(brow, t("live.restart_admin"), lambda: app.restart(admin=True), primary=True)
        self.pawn_btn = button(brow, t("live.install_pawnio"), hwlib.install_pawnio)
        self._banner_state = None
        self._set_banner(sensors.Live())  # say what's needed before the first reading

        charts = card(self, t("live.graphs"), t("live.graphs_sub"))
        self.c_temp = LineChart(charts, t("chart.temp"), "°C", 100, empty_text=t("chart.no_temp"))
        self.c_load = LineChart(charts, t("chart.load"), "%", 100)
        self.c_power = LineChart(charts, t("chart.power"), " W", None, empty_text=t("chart.no_power"))
        for c in (self.c_temp, self.c_load, self.c_power):
            c.pack(fill="x", padx=16, pady=(4, 12))

        cpu = card(self, "CPU")
        self.cpu_line = label(cpu, "…", 14)
        self.cpu_line.pack(fill="x", padx=16)
        self.cores = ctk.CTkFrame(cpu, fg_color="transparent", height=1)
        self.cores.pack(fill="x", padx=12, pady=(4, 12))
        self.core_bars: list[tuple[ctk.CTkLabel, ctk.CTkProgressBar]] = []

        gpu = card(self, t("live.gpu"))
        self.gpu_line = label(gpu, "…")
        self.gpu_line.pack(fill="x", padx=16, pady=(0, 12))

        mem = card(self, t("live.mem"))
        self.mem_line = label(mem, "…")
        self.mem_line.pack(fill="x", padx=16)
        self.disk_box = ctk.CTkFrame(mem, fg_color="transparent", height=1)
        self.disk_box.pack(fill="x", padx=12, pady=(4, 12))
        self.disk_rows: dict[str, tuple[ctk.CTkLabel, ctk.CTkProgressBar]] = {}

        sysc = card(self, t("live.system"))
        self.sys_line = label(sysc, "…")
        self.sys_line.pack(fill="x", padx=16, pady=(0, 12))

        top = card(self, t("live.top"))
        self.top_text = ctk.CTkLabel(top, text="…", font=T.mono(13), anchor="w", justify="left", text_color=T.TEXT)
        self.top_text.pack(fill="x", padx=16, pady=(0, 12))

        allc = card(self, t("live.all"))
        self.all_text = ctk.CTkTextbox(allc, height=320, font=T.mono(12), wrap="none", fg_color=T.PANEL,
                                       text_color=T.TEXT)
        self.all_text.pack(fill="x", padx=16, pady=(0, 14))

    def _set_banner(self, live: sensors.Live):
        admin, pawn = winapi.is_admin(), hwlib.pawnio_installed()
        if live.sensor_source == "builtin" and live.cpu_temp is not None:
            state = "ok"
        elif not winapi.IS_WINDOWS:
            state = "nowin"
        elif not admin:
            state = "admin"
        elif not pawn:
            state = "pawnio"
        elif live.sensor_source == "lhm":
            state = "lhm"
        else:
            state = "failed"
        if state == self._banner_state:
            return
        self._banner_state = state
        self.banner_text.configure(text=t(f"live.banner.{state}"),
                                   text_color=T.OK if state in ("ok", "lhm") else T.TEXT)
        self.admin_btn.pack_forget()
        self.pawn_btn.pack_forget()
        if state == "admin":
            self.admin_btn.pack(side="left", padx=4)
            if not pawn:
                self.pawn_btn.pack(side="left", padx=4)
        elif state == "pawnio":
            self.pawn_btn.pack(side="left", padx=4)

    def update_chart(self, h: sensors.History):
        self.c_temp.set([("CPU", T.CPU_LINE, h.series("cpu_temp")), ("GPU", T.GPU_LINE, h.series("gpu_temp"))])
        self.c_load.set([("CPU", T.CPU_LINE, h.series("cpu_load")), ("GPU", T.GPU_LINE, h.series("gpu_load"))])
        self.c_power.set([("CPU", T.CPU_LINE, h.series("cpu_power")), ("GPU", T.GPU_LINE, h.series("gpu_power"))])

    def _ensure_cores(self, n: int):
        if len(self.core_bars) == n:
            return
        for w in self.cores.winfo_children():
            w.destroy()
        self.core_bars = []
        cols = 4
        for i in range(n):
            cell = ctk.CTkFrame(self.cores, fg_color="transparent")
            cell.grid(row=i // cols, column=i % cols, padx=4, pady=1, sticky="ew")
            lab = ctk.CTkLabel(cell, text="", font=T.mono(11), width=70, anchor="w", text_color=T.SUBTEXT)
            lab.pack(side="left")
            b = bar(cell)
            b.pack(side="left", fill="x", expand=True)
            self.core_bars.append((lab, b))
        for c in range(cols):
            self.cores.grid_columnconfigure(c, weight=1)

    def update_live(self, live: sensors.Live):
        self._set_banner(live)
        temp = f"{live.cpu_temp:.0f}°C" if live.cpu_temp is not None else t("live.no_temp")
        power = f"  ·  {live.cpu_power:.0f} W" if live.cpu_power is not None else ""
        mhz = f"{live.cpu_mhz / 1000:.2f} GHz  ·  " if live.cpu_mhz else ""
        self.cpu_line.configure(text=t("live.cpu_line", load=f"{live.cpu_total:.0f}", mhz=mhz, temp=temp,
                                       power=power, cores=live.cpu_count))
        self._ensure_cores(len(live.cpu_cores))
        for i, ((lab, b), pct) in enumerate(zip(self.core_bars, live.cpu_cores)):
            lab.configure(text=f"#{i:<2} {pct:3.0f}%")
            b.set(pct / 100)
            b.configure(progress_color=T.level(pct, 70, 90))

        g = live.gpu
        if g:
            parts = [g.get("name", "GPU")]
            for k, key in [("temperature.gpu", "gpu.temp"), ("utilization.gpu", "gpu.load"),
                           ("power.draw", "gpu.power"), ("clocks.gr", "gpu.core"), ("clocks.mem", "gpu.memclock"),
                           ("fan.speed", "gpu.fan")]:
                if k in g:
                    v = g[k] + ("°C" if k == "temperature.gpu" else "")
                    if k == "power.draw" and "power.limit" in g:
                        v += f" / {g['power.limit']}"
                    parts.append(t(key, v=v))
            parts.append(t("gpu.vram", used=g.get("memory.used", "?"), total=g.get("memory.total", "?")))
            if "pstate" in g:
                parts.append(t("gpu.pstate", v=g["pstate"]))
            self.gpu_line.configure(text="\n".join(parts))
        else:
            self.gpu_line.configure(text=t("gpu.none"))

        used, total, pct = live.ram
        self.mem_line.configure(text=t("live.mem_line", used=f"{used:.1f}", total=f"{total:.0f}", pct=f"{pct:.0f}",
                                       swap=f"{live.swap[0]:.1f}", read=f"{live.disk_read_mb_s:.1f}",
                                       write=f"{live.disk_write_mb_s:.1f}", down=fmt_rate(live.net_down_kb_s),
                                       up=fmt_rate(live.net_up_kb_s)))
        for mount, used_gb, total_gb, dpct in live.disks:
            if mount not in self.disk_rows:
                row = ctk.CTkFrame(self.disk_box, fg_color="transparent")
                row.pack(fill="x", pady=1)
                lab = label(row, "", 13, width=280)
                lab.pack(side="left")
                b = bar(row, 8)
                b.pack(side="left", fill="x", expand=True, padx=6)
                self.disk_rows[mount] = (lab, b)
            lab, b = self.disk_rows[mount]
            lab.configure(text=t("live.disk", mount=mount, free=f"{total_gb - used_gb:.0f}", total=f"{total_gb:.0f}"))
            b.set(dpct / 100)
            b.configure(progress_color=T.level(dpct, 85, 93))

        lines = []
        if live.battery:
            pct, plugged, secs = live.battery
            if plugged:
                lines.append(t("live.batt_plugged", pct=f"{pct:.0f}"))
            elif secs:
                lines.append(t("live.batt_left", pct=f"{pct:.0f}", left=fmt_duration(secs)))
            else:
                lines.append(t("live.batt_on", pct=f"{pct:.0f}"))
        power_mode = winapi.get_power_mode()
        lines.append(t("live.sys_line", up=fmt_duration(live.uptime_s), n=live.process_count,
                       power=t(f"power.{power_mode}") if power_mode else "–"))
        self.sys_line.configure(text="\n".join(lines))

        self.top_text.configure(text="\n".join(
            f"{name[:28]:<28} CPU {cpu:5.1f}%   RAM {ram:7.0f} MB" for name, cpu, ram in live.top) or "–")

        self.all_text.configure(state="normal")
        self.all_text.delete("1.0", "end")
        self.all_text.insert("1.0", format_sensors(live.lhm) if live.lhm else t("live.all_none"))
        self.all_text.configure(state="disabled")


class CleanerPage(Page):
    key = "cleaner"

    def __init__(self, app):
        super().__init__(app)
        c = card(self, t("clean.drives"))
        self.drive_box = ctk.CTkFrame(c, fg_color="transparent", height=1)
        self.drive_box.pack(fill="x", padx=16, pady=(0, 12))
        self.drive_rows: dict[str, tuple[ctk.CTkLabel, ctk.CTkProgressBar]] = {}

        box = card(self, t("clean.pick"))
        self.checks: dict[str, tuple[ctk.CTkCheckBox, ctk.CTkLabel]] = {}
        admin = winapi.is_admin()
        for target in cleaner.TARGETS:
            row = ctk.CTkFrame(box, fg_color="transparent")
            row.pack(fill="x", padx=14, pady=2)
            var = ctk.BooleanVar(value=not target.needs_admin)
            cb = ctk.CTkCheckBox(row, text=t(f"clean.{target.key}"), variable=var, font=font(13),
                                 text_color=T.TEXT, fg_color=T.BUTTON)
            if target.needs_admin and not admin:
                cb.configure(state="disabled")
                var.set(False)
            cb.pack(side="left")
            size = label(row, "…", 12, T.SUBTEXT)
            size.pack(side="right", padx=6)
            cb.var = var  # type: ignore[attr-defined]
            self.checks[target.key] = (cb, size)
        if not admin:
            hint = ctk.CTkFrame(box, fg_color="transparent")
            hint.pack(fill="x", padx=14, pady=(4, 0))
            label(hint, t("clean.admin_hint"), 12, T.SUBTEXT).pack(side="left")
            button(hint, t("live.restart_admin"), lambda: app.restart(admin=True)).pack(side="right")
        btns = ctk.CTkFrame(box, fg_color="transparent")
        btns.pack(fill="x", padx=12, pady=12)
        button(btns, t("clean.measure"), self.measure, width=90).pack(side="left", padx=4)
        self.clean_btn = button(btns, t("clean.go"), self.clean, primary=True)
        self.clean_btn.pack(side="left", padx=4)
        self.result = label(btns, "", 13, T.OK)
        self.result.pack(side="left", padx=10)

        big = card(self, t("clean.big"), t("clean.big_sub"))
        brow = ctk.CTkFrame(big, fg_color="transparent")
        brow.pack(fill="x", padx=12)
        self.where = ctk.CTkOptionMenu(brow, values=[t("clean.where_home")], font=font(13), width=220,
                                       fg_color=T.CARD, button_color=T.BORDER, button_hover_color=T.NAV_HOVER,
                                       text_color=T.TEXT)
        self.where.pack(side="left", padx=4, pady=4)
        self.scan_btn = button(brow, t("clean.scan"), self.scan_big, primary=True)
        self.scan_btn.pack(side="left", padx=4, pady=4)
        button(brow, t("clean.downloads"), lambda: modes.open_target("%USERPROFILE%\\Downloads")).pack(side="left", padx=4)
        self.big_list = ctk.CTkFrame(big, fg_color="transparent", height=1)
        self.big_list.pack(fill="x", padx=12, pady=(4, 12))
        self._measured = False

    def on_show(self):
        # Reading the drives can take a moment (a sleeping USB disk): do it
        # off the window thread so the page appears at once.
        def work():
            drives = cleaner.drives()
            self.app.call(lambda: self._show_drives(drives))
        threading.Thread(target=work, daemon=True).start()
        if not self._measured:
            self.measure()

    def _show_drives(self, drives):
        fill_drive_rows(self.drive_box, self.drive_rows, drives)
        self.where.configure(values=[t("clean.where_home")] + [t("clean.where_drive", drive=d[0]) for d in drives])
        if not self.where.get():
            self.where.set(t("clean.where_home"))

    def measure(self):
        self._measured = True
        for _cb, size in self.checks.values():
            size.configure(text=t("clean.counting"))

        def work():
            for target in cleaner.TARGETS:
                n = cleaner.measure(target)
                self.app.call(lambda k=target.key, n=n: self.checks[k][1].configure(text=cleaner.human(n)))
        threading.Thread(target=work, daemon=True).start()

    def clean(self):
        chosen = [x for x in cleaner.TARGETS if self.checks[x.key][0].var.get()]
        if not chosen:
            return
        names = "\n".join("• " + t(f"clean.{x.key}") for x in chosen)
        if not messagebox.askyesno(t("clean.confirm_title"), t("clean.confirm", names=names)):
            return
        self.clean_btn.configure(state="disabled", text=t("clean.cleaning"))

        def work():
            freed = sum(cleaner.clean(x) for x in chosen)

            def done():
                self.clean_btn.configure(state="normal", text=t("clean.go"))
                self.result.configure(text=t("clean.freed", size=cleaner.human(freed)))
                self.on_show()
                self.measure()
            self.app.call(done)
        threading.Thread(target=work, daemon=True).start()

    def scan_big(self):
        self.scan_btn.configure(state="disabled", text=t("clean.scanning"))
        for w in self.big_list.winfo_children():
            w.destroy()

        choice = self.where.get()
        root = Path.home()
        for d in cleaner.drives():
            if choice == t("clean.where_drive", drive=d[0]):
                root = Path(d[0])

        def work():
            found = cleaner.biggest_files(root, top=20)
            self.app.call(lambda: self.show_big(found))
        threading.Thread(target=work, daemon=True).start()

    def show_big(self, found):
        self.scan_btn.configure(state="normal", text=t("clean.rescan"))
        if not found:
            label(self.big_list, t("clean.no_big")).pack(anchor="w")
        for size, path in found:
            row = ctk.CTkFrame(self.big_list, fg_color="transparent")
            row.pack(fill="x", pady=1)
            ctk.CTkLabel(row, text=f"{cleaner.human(size):>9}", font=T.mono(13), width=90,
                         text_color=T.TEXT).pack(side="left")
            label(row, path, 12).pack(side="left", fill="x", expand=True)
            button(row, t("clean.show"), lambda p=path: show_in_explorer(p), width=110, height=28).pack(side="right")


def fill_drive_rows(box, rows: dict, drives) -> None:
    """One line and bar per drive: free space, size, how full."""
    for mount, total, used, free in drives:
        if mount not in rows:
            row = ctk.CTkFrame(box, fg_color="transparent")
            row.pack(fill="x", pady=2)
            lab = label(row, "", 13, width=300)
            lab.pack(side="left")
            b = bar(row, 8)
            b.pack(side="left", fill="x", expand=True, padx=(6, 0))
            rows[mount] = (lab, b)
        lab, b = rows[mount]
        pct = used / total * 100 if total else 0
        lab.configure(text=t("live.disk", mount=mount.rstrip("\\/"), free=f"{free / 1024**3:.0f}",
                             total=f"{total / 1024**3:.0f}"))
        b.set(pct / 100)
        b.configure(progress_color=T.level(pct, 85, 93))


def show_in_explorer(path: str) -> None:
    if winapi.IS_WINDOWS:
        subprocess.Popen(["explorer", "/select,", path])


class LauncherPage(Page):
    key = "launcher"

    def __init__(self, app):
        super().__init__(app)
        top = ctk.CTkFrame(self, fg_color="transparent")
        top.pack(fill="x", padx=4, pady=(0, 4))
        button(top, t("launcher.add_file"), self.add_file, primary=True).pack(side="left", padx=(0, 6))
        button(top, t("launcher.add_folder"), self.add_folder).pack(side="left", padx=6)
        button(top, t("launcher.add_url"), self.add_url).pack(side="left", padx=6)
        self.groups = ctk.CTkFrame(self, fg_color="transparent", height=1)
        self.groups.pack(fill="x")
        self.render()

    def render(self):
        for w in self.groups.winfo_children():
            w.destroy()
        if not self.app.cfg["launcher"]:
            empty = card(self.groups)
            label(empty, t("launcher.empty"), 14, wraplength=640).pack(padx=16, pady=18)
            return
        for gi, group in enumerate(self.app.cfg["launcher"]):
            c = card(self.groups, group_label(group["group"]))
            grid = ctk.CTkFrame(c, fg_color="transparent")
            grid.pack(fill="x", padx=12, pady=(0, 12))
            for i, item in enumerate(group["items"]):
                kind = "globe" if "://" in item["target"] else "folder" if not Path(
                    os.path.expandvars(item["target"])).suffix else "launcher"
                b = ctk.CTkButton(grid, text=item["name"], font=font(13), height=44, anchor="w", corner_radius=6,
                                  image=ctk_image(icons.icon(kind, 18, icons.PAGE_COLOURS["launcher"] if kind == "launcher"
                                                             else "#2f8cff" if kind == "globe" else "#e0a21c")),
                                  fg_color=T.PANEL, hover_color=T.NAV_HOVER, text_color=T.TEXT,
                                  command=lambda target=item["target"]: self.launch(target))
                b.grid(row=i // 4, column=i % 4, padx=4, pady=4, sticky="ew")
                b.bind("<Button-3>", lambda e, g=gi, n=i: self.remove(g, n))
            for col in range(4):
                grid.grid_columnconfigure(col, weight=1)
        label(self.groups, t("launcher.right_click"), 12, T.FAINT).pack(anchor="w", padx=8, pady=4)

    def launch(self, target):
        try:
            modes.open_target(target)
        except OSError as exc:
            messagebox.showerror(t("launcher.cant_open"), f"{target}\n\n{exc}")

    def _add(self, name: str, target: str):
        launcher = self.app.cfg["launcher"]
        custom = next((g for g in launcher if g["group"] in ("自訂", "Custom")), None)
        if custom is None:
            custom = {"group": "自訂", "items": []}
            launcher.append(custom)
        custom["items"].append({"name": name, "target": target})
        self.app.cfg["launcher"] = launcher
        self.render()

    def add_file(self):
        path = filedialog.askopenfilename(title=t("launcher.pick_file"))
        if path:
            self._add(Path(path).stem, os.path.normpath(path))

    def add_folder(self):
        path = filedialog.askdirectory(title=t("launcher.pick_folder"))
        if path:
            self._add(Path(path).name or path, os.path.normpath(path))

    def add_url(self):
        url = ctk.CTkInputDialog(title=t("launcher.add_url"), text=t("launcher.url_prompt")).get_input()
        if not url:
            return
        if "://" not in url:
            url = "https://" + url
        name = ctk.CTkInputDialog(title=t("launcher.add_url"), text=t("launcher.name_prompt")).get_input() or url
        self._add(name, url)

    def remove(self, gi, n):
        launcher = self.app.cfg["launcher"]
        item = launcher[gi]["items"][n]
        if messagebox.askyesno(t("launcher.remove_title"), t("launcher.remove", name=item["name"])):
            del launcher[gi]["items"][n]
            if not launcher[gi]["items"]:
                del launcher[gi]
            self.app.cfg["launcher"] = launcher
            self.render()


AVATAR_COLOURS = ["#7c5cff", "#2f8cff", "#25b36a", "#ff8a3d", "#e0457b", "#16a9cc", "#e0a21c", "#6a7bff"]


class StartupRow(ctk.CTkFrame):
    """One app: letter badge, name, where it comes from, and a three-way
    switch: at login / delayed / off."""

    def __init__(self, master, page: "StartupPage", item: startup.StartupItem):
        super().__init__(master, fg_color="transparent")
        self.page, self.item = page, item
        colour = AVATAR_COLOURS[sum(map(ord, item.display)) % len(AVATAR_COLOURS)]
        badge = ctk.CTkLabel(self, text=(item.display[:1] or "?").upper(), width=34, height=34, corner_radius=8,
                             fg_color=colour, text_color="#ffffff", font=font(15, "bold"))
        badge.pack(side="left", padx=(0, 12), pady=4)
        text = ctk.CTkFrame(self, fg_color="transparent")
        text.pack(side="left", fill="x", expand=True)
        label(text, item.display, 14, weight="bold").pack(anchor="w")
        source = t("startup.src.machine") if item.kind == "run_machine" else t("startup.src.user")
        label(text, f"{source}  ·  {os.path.basename(item.exe) or item.name}", 11, T.FAINT).pack(anchor="w")
        self.names = {k: t(f"startup.state.{k}") for k in startup.STATES}
        values = [self.names["on"], self.names["off"]] if item.kind == "run_machine" else \
            [self.names[k] for k in startup.STATES]
        self.switch = ctk.CTkSegmentedButton(self, values=values, font=font(12), height=30,
                                             selected_color=T.BUTTON, selected_hover_color=T.BUTTON_HOVER,
                                             fg_color=T.BORDER, unselected_color=T.PANEL,
                                             unselected_hover_color=T.NAV_HOVER, text_color=T.TEXT,
                                             command=self._changed)
        self.switch.set(self.names[item.state])
        self.switch.pack(side="right")

    def _changed(self, value):
        state = next(k for k, v in self.names.items() if v == value)
        if not self.page.change(self.item, state):
            self.switch.set(self.names[self.item.state])


class StartupPage(Page):
    key = "startup"

    def __init__(self, app):
        super().__init__(app)
        top = card(self)
        row = ctk.CTkFrame(top, fg_color="transparent")
        row.pack(fill="x", padx=16, pady=14)
        self.counts: dict[str, ctk.CTkLabel] = {}
        for key in startup.STATES:
            box = ctk.CTkFrame(row, fg_color=T.PANEL, corner_radius=6)
            box.pack(side="left", padx=(0, 8))
            n = label(box, "0", 22, weight="bold")
            n.pack(anchor="w", padx=14, pady=(8, 0))
            label(box, t(f"startup.count.{key}"), 12, T.SUBTEXT).pack(anchor="w", padx=14, pady=(0, 8))
            self.counts[key] = n
        self.optimise_btn = button(row, t("startup.optimise"), self.optimise, primary=True, height=40)
        self.optimise_btn.pack(side="right")
        self.warn = ctk.CTkFrame(top, fg_color="transparent", height=1)
        self.warn.pack(fill="x", padx=16)
        self.timing = label(top, "", 12, T.FAINT)
        self.timing.pack(anchor="w", padx=16, pady=(0, 12))
        self.sections = ctk.CTkFrame(self, fg_color="transparent", height=1)
        self.sections.pack(fill="x")
        self.items: list[startup.StartupItem] = []

    def on_show(self):
        if not winapi.IS_WINDOWS:
            self.render()
            return

        def work():  # registry, shortcuts and program names: off the window thread
            items = startup.list_items(self.app.cfg)
            auto = startup.autostart_enabled()
            self.app.call(lambda: self._loaded(items, auto))
        threading.Thread(target=work, daemon=True).start()

    def _loaded(self, items, auto):
        key = [(i.name, i.state) for i in items]
        if key == getattr(self, "_shown", None):
            self._autostart = auto
            self.update_summary()
            return  # nothing changed: keep the rows as they are
        self.items, self._autostart, self._shown = items, auto, key
        self.render()

    def update_summary(self):
        for key, lab in self.counts.items():
            lab.configure(text=str(sum(1 for i in self.items if i.state == key)))
        todo = self._suggested()
        self.optimise_btn.configure(text=t("startup.optimise_n", n=len(todo)) if todo else t("startup.optimised"),
                                    state="normal" if todo else "disabled")
        self.timing.configure(text=t("startup.timing", delay=self.app.cfg["startup_delay_s"],
                                     gap=self.app.cfg["startup_gap_s"]))
        for w in self.warn.winfo_children():
            w.destroy()
        if any(i.state == "delayed" for i in self.items) and not getattr(self, "_autostart", True):
            label(self.warn, t("startup.need_autostart"), 12, T.WARN).pack(side="left", pady=(0, 6))
            button(self.warn, t("startup.turn_on"), self._autostart_on, height=28).pack(side="right", pady=(0, 6))
        self._shown = [(i.name, i.state) for i in self.items]

    def render(self):
        for w in self.sections.winfo_children():
            w.destroy()
        self.update_summary()
        if not self.items:
            c = card(self.sections)
            label(c, t("startup.none"), 13, T.FAINT).pack(anchor="w", padx=16, pady=14)
            return
        for advice in ("delay", "other", "keep"):
            group = sorted((i for i in self.items if i.advice == advice), key=lambda i: i.display.lower())
            if not group:
                continue
            c = card(self.sections, t(f"startup.group.{advice}"), t(f"startup.group.{advice}.sub"))
            for item in group:
                StartupRow(c, self, item).pack(fill="x", padx=16, pady=2)
            ctk.CTkFrame(c, height=8, fg_color="transparent").pack()

    def _suggested(self) -> list[startup.StartupItem]:
        return [i for i in self.items if i.advice == "delay" and i.state == "on" and i.movable]

    def change(self, item: startup.StartupItem, state: str) -> bool:
        if item.kind == "run_machine" and not winapi.is_admin():
            messagebox.showinfo("Baron Hub", t("startup.machine_admin"))
            return False
        try:
            startup.set_state(item, state, self.app.cfg)
        except (OSError, ValueError) as exc:
            messagebox.showerror(t("common.cant"), str(exc))
            return False
        self.update_summary()
        self.app.settings_page.sync()
        return True

    def optimise(self):
        todo = self._suggested()
        if not todo:
            return
        names = "\n".join("• " + i.display for i in todo)
        if not messagebox.askyesno(t("startup.optimise"), t("startup.optimise_confirm", names=names)):
            return
        failed = []
        for item in todo:
            try:
                startup.set_state(item, "delayed", self.app.cfg)
            except (OSError, ValueError):
                failed.append(item.display)
        if not startup.autostart_enabled():
            startup.set_autostart(True)
        self._autostart = True
        self.render()
        self.app.settings_page.sync()
        if failed:
            messagebox.showwarning("Baron Hub", t("startup.some_failed", names=", ".join(failed)))

    def _autostart_on(self):
        startup.set_autostart(True)
        self._autostart = True
        self.update_summary()
        self.app.settings_page.sync()


class SettingsPage(Page):
    key = "settings"
    THEMES = ["system", "light", "dark"]
    LANGS = ["auto", "zh_Hant", "zh_Hans", "en"]

    def __init__(self, app):
        super().__init__(app)
        look = card(self, t("settings.look"))
        row = ctk.CTkFrame(look, fg_color="transparent")
        row.pack(fill="x", padx=16, pady=4)
        label(row, t("settings.theme"), 14).pack(side="left")
        self.theme_names = {k: t(f"settings.theme.{k}") for k in self.THEMES}
        self.theme_menu = ctk.CTkSegmentedButton(row, values=list(self.theme_names.values()), font=font(13),
                                                 selected_color=T.BUTTON, selected_hover_color=T.BUTTON_HOVER,
                                                 fg_color=T.BORDER, unselected_color=T.PANEL,
                                                 unselected_hover_color=T.NAV_HOVER, text_color=T.TEXT,
                                                 command=self._pick_theme)
        self.theme_menu.pack(side="right")
        row = ctk.CTkFrame(look, fg_color="transparent")
        row.pack(fill="x", padx=16, pady=(4, 12))
        label(row, t("settings.language"), 14).pack(side="left")
        self.lang_names = {k: t(f"settings.lang.{k}") for k in self.LANGS}
        self.lang_menu = ctk.CTkOptionMenu(row, values=list(self.lang_names.values()), font=font(13),
                                           fg_color=T.BUTTON, button_color=T.BUTTON, button_hover_color=T.BUTTON_HOVER,
                                           text_color=T.BUTTON_TEXT, command=self._pick_lang)
        self.lang_menu.pack(side="right")

        c = card(self, t("settings.general"))
        self.autostart = switch(c, t("settings.autostart"), lambda: self._autostart(bool(self.autostart.get())))
        self.autostart.pack(anchor="w", padx=16, pady=6)
        self.admin_start = switch(c, t("settings.admin_start"), lambda: self._admin_start(bool(self.admin_start.get())))
        self.admin_start.pack(anchor="w", padx=16, pady=6)
        self.overlay_start = switch(c, t("settings.overlay_start"),
                                    lambda: self._set("overlay_on_start", bool(self.overlay_start.get())))
        self.overlay_start.pack(anchor="w", padx=16, pady=6)
        crow = ctk.CTkFrame(c, fg_color="transparent")
        crow.pack(fill="x", padx=16, pady=6)
        label(crow, t("settings.close_action"), 13).pack(side="left")
        self.close_names = {k: t(f"settings.close.{k}") for k in ("ask", "tray", "quit")}
        self.close_menu = ctk.CTkSegmentedButton(crow, values=list(self.close_names.values()), font=font(12),
                                                 selected_color=T.BUTTON, selected_hover_color=T.BUTTON_HOVER,
                                                 fg_color=T.BORDER, unselected_color=T.PANEL,
                                                 unselected_hover_color=T.NAV_HOVER, text_color=T.TEXT,
                                                 command=lambda v: self._set("close_action", next(
                                                     k for k, n in self.close_names.items() if n == v)))
        self.close_menu.pack(side="right")
        self.auto_cool = switch(c, t("settings.auto_cool"), lambda: self._set("auto_cool", bool(self.auto_cool.get())))
        self.auto_cool.pack(anchor="w", padx=16, pady=(6, 4))
        arow = ctk.CTkFrame(c, fg_color="transparent")
        arow.pack(fill="x", padx=16, pady=(4, 12))
        self.admin_state = label(arow, "", 12, T.SUBTEXT)
        self.admin_state.pack(side="left")
        if not winapi.is_admin() and winapi.IS_WINDOWS:
            button(arow, t("live.restart_admin"), lambda: app.restart(admin=True)).pack(side="right")

        n = card(self, t("settings.numbers"))
        self.entries = {}
        for key in ["low_space_gb", "auto_cool_temp_c", "startup_delay_s", "startup_gap_s"]:
            row = ctk.CTkFrame(n, fg_color="transparent")
            row.pack(fill="x", padx=16, pady=3)
            label(row, t(f"settings.{key}"), 14).pack(side="left")
            e = ctk.CTkEntry(row, width=80, font=font(13))
            e.pack(side="right")
            e.bind("<FocusOut>", lambda _e, k=key, w=e: self._set_num(k, w))
            e.bind("<Return>", lambda _e, k=key, w=e: self._set_num(k, w))
            self.entries[key] = e
        ctk.CTkFrame(n, height=8, fg_color="transparent").pack()

        adv = card(self, t("settings.advanced"), t("settings.advanced_sub"))
        row = ctk.CTkFrame(adv, fg_color="transparent")
        row.pack(fill="x", padx=12, pady=(6, 6))
        button(row, t("settings.import"), self.import_file, primary=True).pack(side="left", padx=4)
        button(row, t("settings.export"), self.export_file).pack(side="left", padx=4)
        button(row, t("settings.rerun"), lambda: SetupWizard(app)).pack(side="left", padx=4)
        row = ctk.CTkFrame(adv, fg_color="transparent")
        row.pack(fill="x", padx=12, pady=(0, 12))
        button(row, t("settings.open_file"), lambda: modes.open_target(str(app.cfg.path))).pack(side="left", padx=4)
        button(row, t("settings.reload"), app.reload).pack(side="left", padx=4)

        about = ctk.CTkFrame(self, fg_color="transparent")
        about.pack(fill="x", pady=12)
        ctk.CTkLabel(about, text="", image=ctk_image(icons.logo(32))).pack(side="left", padx=(8, 8))
        label(about, f"Baron Hub {__version__}  ·  MIT", 12, T.FAINT).pack(side="left")
        self.sync()

    def _set(self, key, value):
        self.app.cfg[key] = value

    def _pick_theme(self, name):
        key = next(k for k, v in self.theme_names.items() if v == name)
        self.app.cfg["theme"] = key
        self.app.apply_theme()

    def _pick_lang(self, name):
        key = next(k for k, v in self.lang_names.items() if v == name)
        if key == self.app.cfg["language"]:
            return
        self.app.cfg["language"] = key
        if messagebox.askyesno("Baron Hub", t("settings.lang_restart")):
            self.app.restart()

    def _autostart(self, on: bool):
        if not on and startup.admin_task_enabled():
            if not startup.set_admin_task(False):
                messagebox.showerror(t("common.cant"), t("settings.need_admin"))
        startup.set_autostart(on)
        self.sync()

    def _admin_start(self, on: bool):
        if not winapi.is_admin():
            messagebox.showinfo("Baron Hub", t("settings.need_admin"))
        elif startup.set_admin_task(on):
            if on:
                startup.set_autostart(False)  # the task replaces the normal autostart
        else:
            messagebox.showerror(t("common.cant"), t("settings.task_failed"))
        self.sync()

    def import_file(self):
        path = filedialog.askopenfilename(title=t("settings.pick_file"),
                                          filetypes=[("JSON", "*.json"), (t("common.all_files"), "*.*")])
        if not path:
            return
        try:
            self.app.cfg.import_file(Path(path))
        except ValueError as exc:
            messagebox.showerror(t("settings.bad_file"), str(exc))
            return
        self.app.refresh_pages()
        messagebox.showinfo("Baron Hub", t("settings.imported"))

    def export_file(self):
        path = filedialog.asksaveasfilename(title=t("settings.export"), defaultextension=".json",
                                            initialfile="baron-hub.settings.json", filetypes=[("JSON", "*.json")])
        if path:
            self.app.cfg.export_file(Path(path))

    def _set_num(self, key, widget):
        try:
            self.app.cfg[key] = max(0, int(widget.get()))
        except ValueError:
            widget.delete(0, "end")
            widget.insert(0, str(self.app.cfg[key]))

    def sync(self):
        cfg = self.app.cfg
        for sw, on in [(self.overlay_start, cfg["overlay_on_start"]), (self.auto_cool, cfg["auto_cool"])]:
            sw.select() if on else sw.deselect()

        def work():  # schtasks takes a moment: ask it off the window thread
            task = startup.admin_task_enabled()
            auto = task or startup.autostart_enabled()

            def put():
                for sw, on in [(self.autostart, auto), (self.admin_start, task)]:
                    sw.select() if on else sw.deselect()
            self.app.call(put)
        threading.Thread(target=work, daemon=True).start()
        self.theme_menu.set(self.theme_names.get(cfg["theme"], self.theme_names["system"]))
        self.close_menu.set(self.close_names.get(cfg["close_action"], self.close_names["ask"]))
        self.lang_menu.set(self.lang_names.get(cfg["language"], self.lang_names["auto"]))
        self.admin_state.configure(text=t("settings.is_admin") if winapi.is_admin() else t("settings.not_admin"))
        for key, e in self.entries.items():
            e.delete(0, "end")
            e.insert(0, str(cfg[key]))


# ==========================================================================
# Main window
# ==========================================================================
NAV = ["home", "live", "cleaner", "launcher", "startup", "settings"]


class BaronHub(TitleBarMixin, ctk.CTk):
    def __init__(self, cfg: Config, start_hidden: bool = False):
        self.cfg = cfg
        ctk.set_appearance_mode(cfg["theme"] if cfg["theme"] in ("light", "dark") else "system")
        super().__init__(fg_color=T.BG)
        self.jobs: queue.Queue = queue.Queue()
        self.stop = threading.Event()
        self.history = sensors.History(300)
        self.active_mode: str | None = None
        self.title("Baron Hub")
        self.geometry("1060x720")
        self.minsize(860, 560)
        self.set_window_icon(self)
        self.protocol("WM_DELETE_WINDOW", self.on_close)  # X: keep running in the tray, or quit
        self.shown = True  # read by the polling thread, which must not call Tk

        side = ctk.CTkFrame(self, width=236, corner_radius=0, fg_color=T.BG)
        side.pack(side="left", fill="y")
        side.pack_propagate(False)
        brand = ctk.CTkFrame(side, fg_color="transparent")
        brand.pack(fill="x", padx=16, pady=(18, 14))
        ctk.CTkLabel(brand, text="", image=ctk_image(icons.logo(36))).pack(side="left")
        names = ctk.CTkFrame(brand, fg_color="transparent")
        names.pack(side="left", padx=10)
        label(names, "Baron Hub", 16, weight="bold").pack(anchor="w")
        label(names, t("app.tagline"), 11, T.SUBTEXT).pack(anchor="w")

        self.content = ctk.CTkFrame(self, corner_radius=8, fg_color=T.PANEL)
        self.content.pack(side="left", fill="both", expand=True, pady=(0, 0))
        self.home = HomePage(self)
        self.settings_page = SettingsPage(self)
        self.pages: dict[str, Page] = {
            "home": self.home, "live": LivePage(self), "cleaner": CleanerPage(self),
            "launcher": LauncherPage(self), "startup": StartupPage(self), "settings": self.settings_page,
        }
        # All pages sit on top of each other and the chosen one is raised:
        # switching then costs no re-layout of hundreds of widgets.
        self.content.grid_rowconfigure(0, weight=1)
        self.content.grid_columnconfigure(0, weight=1)
        for page in self.pages.values():
            page.grid(row=0, column=0, sticky="nsew", padx=20, pady=12)
        self.nav: dict[str, tuple[ctk.CTkFrame, ctk.CTkButton]] = {}
        for key in NAV:
            row = ctk.CTkFrame(side, fg_color="transparent", height=40)
            row.pack(fill="x", padx=8, pady=1)
            mark = ctk.CTkFrame(row, width=3, height=18, corner_radius=2, fg_color="transparent")
            mark.pack(side="left", padx=(0, 2))
            b = ctk.CTkButton(row, text=t(f"page.{key}.nav"), anchor="w", font=font(14), height=40, corner_radius=6,
                              image=ctk_image(icons.icon(key, 20, icons.PAGE_COLOURS[key])), compound="left",
                              fg_color="transparent", text_color=T.TEXT, hover_color=T.NAV_HOVER,
                              command=lambda k=key: self.show_page(k))
            b.pack(side="left", fill="x", expand=True)
            self.nav[key] = (mark, b)
        self.current: str | None = None
        self.show_page("home")

        self.overlay: Overlay | None = None
        if cfg["overlay_on_start"]:
            self.toggle_overlay()

        self.tray = None
        self._start_tray()
        self._last_low_warn = 0.0
        self._hot_since: float | None = None
        threading.Thread(target=self._poll_loop, daemon=True).start()
        self.after(100, self._drain_jobs)
        if start_hidden:
            self.hide_window()
        if not start_hidden and (cfg.first_run or not cfg["setup_done"]):
            self.after(400, lambda: SetupWizard(self))

    # -- look ------------------------------------------------------------------
    def set_window_icon(self, window) -> None:
        """Our logo in the title bar and taskbar (customtkinter would put
        its own there otherwise)."""
        try:
            ico = config_dir() / "BaronHub.ico"
            if not getattr(BaronHub, "_ico_written", False):  # once per run, so an update brings the new logo
                icons.write_ico(ico)
                BaronHub._ico_written = True
            if winapi.IS_WINDOWS:
                window.after(250, lambda: window.iconbitmap(str(ico)))
                window.iconbitmap(str(ico))
                window.after(300, lambda: paint_title_bar(window))
            else:
                from PIL import ImageTk
                photo = ImageTk.PhotoImage(icons.logo(64))
                window.iconphoto(True, photo)
                window._logo_photo = photo  # keep a reference
        except Exception:
            pass

    def apply_theme(self):
        ctk.set_appearance_mode(self.cfg["theme"] if self.cfg["theme"] in ("light", "dark") else "system")
        self.after(50, self._redraw_charts)

    def _redraw_charts(self):
        self.home.chart.redraw()
        live = self.pages["live"]
        for c in (live.c_temp, live.c_load, live.c_power):
            c.redraw()

    # -- threading helpers -------------------------------------------------
    def call(self, fn) -> None:
        """Run `fn` on the Tk thread (safe from any thread)."""
        self.jobs.put(fn)

    def _drain_jobs(self):
        if winapi.show_requested():  # Baron Hub was opened again
            self.show_window()
        try:
            while True:
                self.jobs.get_nowait()()
        except queue.Empty:
            pass
        if not self.stop.is_set():
            self.after(100, self._drain_jobs)

    # -- navigation ---------------------------------------------------------
    def show_page(self, key: str) -> None:
        if key == self.current:
            return
        if self.current:
            mark, b = self.nav[self.current]
            mark.configure(fg_color="transparent")
            b.configure(fg_color="transparent")
        page = self.pages[key]
        page._parent_canvas.yview_moveto(0)  # start at the top
        page._parent_frame.tkraise()
        mark, b = self.nav[key]
        mark.configure(fg_color=T.ACCENT)
        b.configure(fg_color=T.NAV_SEL)
        self.current = key
        self.pages[key].on_show()
        if key in ("home", "live"):
            self.pages[key].update_chart(self.history)

    def hide_window(self):
        self.shown = False
        self.withdraw()

    def on_close(self):
        action = self.cfg["close_action"]
        if action == "quit":
            self.quit_app()
        elif action == "tray":
            self.hide_window()
        else:
            CloseDialog(self)

    def show_window(self):
        self.shown = True
        self.deiconify()
        if self.state() == "iconic":
            self.state("normal")
        self.attributes("-topmost", True)  # Windows only lets a window jump to the front like this
        self.lift()
        self.focus_force()
        self.after(200, lambda: self.attributes("-topmost", False))

    def reload(self):
        self.cfg.load()
        self.refresh_pages()
        messagebox.showinfo("Baron Hub", t("settings.reloaded"))

    def refresh_pages(self):
        self.pages["launcher"].render()
        self.settings_page.sync()

    def restart(self, admin: bool = False) -> None:
        """Start a new copy (as admin if asked) and close this one."""
        args = ["--wait"]
        if admin:
            if not winapi.relaunch_as_admin(args):
                return  # UAC cancelled
        else:
            cmd = [sys.executable, *args] if getattr(sys, "frozen", False) else [sys.executable, "-m", "baron_hub", *args]
            subprocess.Popen(cmd, close_fds=True)
        self.quit_app()

    # -- features -----------------------------------------------------------
    def apply_mode(self, key: str) -> None:
        mode = self.cfg["modes"][key]
        name = mode_label(key, mode)
        self.home.mode_status.configure(text=t("home.switching", mode=name))

        def work():
            log = modes.apply_mode(mode)
            text = t("home.switched", mode=name) + " " + format_mode_log(log)

            def done():
                self.active_mode = key
                self.home.mode_status.configure(text=text)
                self.home.mark_active()
            self.call(done)
            self.notify(t("home.switched", mode=name))
        threading.Thread(target=work, daemon=True).start()

    def toggle_overlay(self):
        if self.overlay and self.overlay.winfo_exists():
            self.overlay.destroy()
            self.overlay = None
        else:
            self.overlay = Overlay(self)

    # -- background polling -------------------------------------------------
    def _poll_loop(self):
        monitor.psutil.cpu_percent(interval=None)  # prime the counter
        collector = sensors.Collector(self.cfg["lhm_url"])
        while not self.stop.is_set():
            page = self.current if self.shown else None
            graphs = page in ("home", "live")
            overlay = self.overlay is not None
            snap = monitor.snapshot(with_gpu=graphs or overlay or self.cfg["auto_cool"])
            live = None
            if page == "live":
                live = collector.collect()
                self.call(lambda l=live: self.pages["live"].update_live(l))
            elif graphs or overlay:
                live = collector.quick()
            if live is not None:
                self.history.push(live)
                if graphs:
                    self.call(lambda p=page: self.pages[p].update_chart(self.history))
            if overlay:
                self.call(lambda s=snap, l=live: self.overlay and self.overlay.show(s, l))
            if page == "home":
                self.call(lambda s=snap, l=live: self.home.update_stats(s, l))
            self._check_alerts(snap)
            if self.tray:
                self.tray.title = t("tray.title", gb=f"{snap.c_free_gb:.0f}")
            self.stop.wait(1 if graphs else 2 if overlay else 15)
        collector.hwlib.close()

    def _check_alerts(self, snap: monitor.Snapshot):
        now = time.time()
        if snap.c_free_gb < self.cfg["low_space_gb"] and now - self._last_low_warn > 3600:
            self._last_low_warn = now
            self.notify(t("alert.low_space", gb=f"{snap.c_free_gb:.1f}"))
        temp = snap.gpu.temp_c
        if self.cfg["auto_cool"] and temp is not None and temp >= self.cfg["auto_cool_temp_c"]:
            self._hot_since = self._hot_since or now
            if now - self._hot_since >= self.cfg["auto_cool_seconds"] and winapi.get_power_mode() == "best_performance":
                winapi.set_power_mode("balanced")
                self.notify(t("alert.too_hot", temp=f"{temp:.0f}"))
                self._hot_since = None
        else:
            self._hot_since = None

    # -- tray -----------------------------------------------------------------
    def notify(self, text: str):
        if self.tray:
            try:
                self.tray.notify(text, "Baron Hub")
            except Exception:  # notifications are best-effort
                pass

    def _start_tray(self):
        try:
            import pystray
        except ImportError:
            return

        def ui(fn):
            return lambda icon, item: self.call(fn)

        mode_items = [pystray.MenuItem(mode_label(k, m), ui(lambda k=k: self.apply_mode(k)))
                      for k, m in self.cfg["modes"].items()]
        menu = pystray.Menu(
            pystray.MenuItem(t("tray.open"), ui(self.show_window), default=True),
            pystray.MenuItem(t("tray.modes"), pystray.Menu(*mode_items)),
            pystray.MenuItem(t("home.overlay"), ui(self.toggle_overlay)),
            pystray.MenuItem(t("page.live.nav"), ui(lambda: (self.show_window(), self.show_page("live")))),
            pystray.MenuItem(t("page.cleaner.nav"), ui(lambda: (self.show_window(), self.show_page("cleaner")))),
            pystray.Menu.SEPARATOR,
            pystray.MenuItem(t("tray.quit"), ui(self.quit_app)),
        )
        self.tray = pystray.Icon("BaronHub", icons.logo(64), "Baron Hub", menu)
        try:
            self.tray.run_detached()
        except Exception:
            self.tray = None

    def quit_app(self):
        self.stop.set()
        if self.tray:
            self.tray.stop()
        self.destroy()


def _single_instance(wait_s: float = 0) -> bool:
    """True if no other Baron Hub is running. With wait_s, keep trying while
    an old copy closes (after a restart)."""
    if not winapi.IS_WINDOWS:
        return True
    deadline = time.time() + wait_s
    while True:
        if winapi.claim_single_instance():
            return True
        if time.time() >= deadline:
            return False
        time.sleep(0.5)


def main(argv: list[str] | None = None) -> int:
    argv = argv or []
    if not _single_instance(15 if "--wait" in argv else 0):
        # Already running (maybe hidden in the tray): bring it to the front.
        if winapi.IS_WINDOWS and not winapi.ask_running_copy_to_show():
            import ctypes
            ctypes.windll.user32.MessageBoxW(None, t("app.already_running"), "Baron Hub", 0x40)
        return 0
    if winapi.IS_WINDOWS:
        try:
            import ctypes
            ctypes.windll.shcore.SetProcessDpiAwareness(2)  # sharp text on high-DPI screens
            # No explicit AppUserModelID: the exe's own identity keeps the
            # window grouped with a pinned shortcut and shows the exe's icon.
            if not getattr(sys, "frozen", False):
                # Running from source: group apart from python.exe so the logo shows.
                ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("BaronHub.Dev")
        except (AttributeError, OSError):
            pass
    cfg = Config()
    lang = i18n.resolve(cfg["language"])
    i18n.set_language(lang)
    T.set_language(lang)
    at_login = "--startup" in argv
    app = BaronHub(cfg, start_hidden=at_login or "--hidden" in argv)
    if at_login and cfg["delayed_startup"]:
        threading.Thread(target=startup.run_delayed, args=(cfg, app.stop.is_set), daemon=True).start()
    app.mainloop()
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
