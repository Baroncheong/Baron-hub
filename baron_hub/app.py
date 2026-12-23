"""Baron Hub window, floating overlay and tray icon."""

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

from baron_hub import __version__, cleaner, detect, modes, monitor, sensors, startup, winapi
from baron_hub.config import Config

FONT = "Microsoft JhengHei UI" if winapi.IS_WINDOWS else "Noto Sans CJK TC"
ACCENT = "#7c5cff"
OK = "#3ecf8e"
WARN = "#f5a524"
BAD = "#f2555a"


def font(size: int = 14, weight: str = "normal") -> ctk.CTkFont:
    return ctk.CTkFont(family=FONT, size=size, weight=weight)


def level_colour(value: float | None, warn: float, bad: float) -> str:
    if value is None:
        return "gray60"
    return BAD if value >= bad else WARN if value >= warn else OK


# ==========================================================================
# Floating overlay
# ==========================================================================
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
        self.label = ctk.CTkLabel(self, text="…", font=ctk.CTkFont(family="Consolas", size=13),
                                  justify="left", anchor="w", text_color="#e8e8f0")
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

    def show(self, snap: monitor.Snapshot, cpu_temp: float | None = None) -> None:
        g = snap.gpu
        t = f"  {cpu_temp:.0f}°C" if cpu_temp is not None else ""
        lines = [f"CPU {snap.cpu_pct:4.0f}%{t}   RAM {snap.ram_pct:3.0f}% ({snap.ram_used_gb:.1f}G)"]
        if g.temp_c is not None:
            lines.append(f"GPU {g.util_pct or 0:4.0f}%   {g.temp_c:.0f}°C  {g.power_w or 0:.0f}W")
        lines.append(f"C:  {snap.c_free_gb:5.1f} GB 剩")
        if snap.battery_pct is not None:
            lines.append(f"電  {snap.battery_pct:3.0f}% {'⚡' if snap.plugged_in else ''}")
        self.label.configure(text="\n".join(lines))



# ==========================================================================
# First-run setup
# ==========================================================================
class SetupWizard(ctk.CTkToplevel):
    """Shown when there are no settings yet: import a settings file, or let
    Baron Hub detect apps and folders and type in a few extras."""

    def __init__(self, app: "BaronHub"):
        super().__init__(app)
        self.app = app
        self.title("Baron Hub 設定")
        self.geometry("720x680")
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
        ctk.CTkLabel(self.body, text="歡迎使用 Baron Hub", font=font(24, "bold")).pack(anchor="w", pady=(0, 6))
        ctk.CTkLabel(self.body, font=font(14), justify="left", anchor="w", wraplength=640, text=(
            "Baron Hub 本身係一個空殼，要先設定好啟動器同模式先用得。揀一個方法：")).pack(fill="x", pady=(0, 16))
        ctk.CTkButton(self.body, text="📄  匯入設定檔（.json）", font=font(16, "bold"), height=56, fg_color=ACCENT,
                      command=self.import_file).pack(fill="x", pady=6)
        ctk.CTkLabel(self.body, text="已經有設定檔（例如由另一部機匯出，或者跟住 README 範例寫）就揀呢個。",
                     font=font(12), text_color="gray60", anchor="w").pack(fill="x")
        ctk.CTkButton(self.body, text="🔍  自動偵測，再自己打幾樣", font=font(16, "bold"), height=56,
                      command=self.detect).pack(fill="x", pady=(18, 6))
        ctk.CTkLabel(self.body, text="自動搵你部機裝咗嘅常見程式同資料夾，你剔要邊啲，再加自己嘅網址。",
                     font=font(12), text_color="gray60", anchor="w").pack(fill="x")
        ctk.CTkButton(self.body, text="遲啲先", font=font(13), fg_color="transparent", border_width=1,
                      command=self.skip).pack(anchor="e", pady=(24, 0))

    def import_file(self):
        path = filedialog.askopenfilename(parent=self, title="揀設定檔", filetypes=[("JSON", "*.json"), ("全部", "*.*")])
        if not path:
            return
        try:
            self.app.cfg.import_file(Path(path))
        except ValueError as exc:
            messagebox.showerror("設定檔有問題", str(exc), parent=self)
            return
        self.finish("已匯入設定檔 ✓")

    def detect(self):
        self.clear()
        ctk.CTkLabel(self.body, text="偵測結果", font=font(22, "bold")).pack(anchor="w")
        hw = ctk.CTkFrame(self.body, corner_radius=10)
        hw.pack(fill="x", pady=8)
        for line in detect.describe_hardware():
            ctk.CTkLabel(hw, text=line, font=font(13), anchor="w").pack(fill="x", padx=12, pady=2)

        found = detect.find_apps() + detect.find_folders()
        self.choices: list[tuple[ctk.BooleanVar, detect.Found]] = []
        box = ctk.CTkFrame(self.body, corner_radius=10)
        box.pack(fill="x", pady=8)
        ctk.CTkLabel(box, text="剔要放入啟動器嘅", font=font(15, "bold"), anchor="w").pack(fill="x", padx=12, pady=(8, 2))
        if not found:
            ctk.CTkLabel(box, text="（冇搵到常見程式，可以喺下面自己加）", font=font(13), text_color="gray60").pack(anchor="w", padx=12)
        for f in found:
            var = ctk.BooleanVar(value=True)
            ctk.CTkCheckBox(box, text=f"{f.name}　·　{f.group}", variable=var, font=font(13)).pack(anchor="w", padx=12, pady=2)
            self.choices.append((var, f))
        self.close_var = ctk.BooleanVar(value=any(f.process for f in found))
        ctk.CTkCheckBox(box, text="溫書／慳電模式自動關閉遊戲平台（Steam、Epic 等）", variable=self.close_var,
                        font=font(13)).pack(anchor="w", padx=12, pady=(8, 10))

        extra = ctk.CTkFrame(self.body, corner_radius=10)
        extra.pack(fill="x", pady=8)
        ctk.CTkLabel(extra, text="自己加網址（每行一個，可以寫「名 | 網址」）", font=font(15, "bold"), anchor="w").pack(fill="x", padx=12, pady=(8, 2))
        self.urls = ctk.CTkTextbox(extra, height=90, font=font(13))
        self.urls.insert("1.0", "")
        self.urls.pack(fill="x", padx=12)
        ctk.CTkLabel(extra, text="自己加資料夾或者程式（每行一個路徑，可以寫「名 | 路徑」）", font=font(15, "bold"),
                     anchor="w").pack(fill="x", padx=12, pady=(10, 2))
        self.paths = ctk.CTkTextbox(extra, height=70, font=font(13))
        self.paths.pack(fill="x", padx=12, pady=(0, 12))

        row = ctk.CTkFrame(self.body, fg_color="transparent")
        row.pack(fill="x", pady=10)
        ctk.CTkButton(row, text="返回", font=font(14), fg_color="transparent", border_width=1,
                      command=self.welcome).pack(side="left")
        ctk.CTkButton(row, text="完成", font=font(15, "bold"), fg_color=ACCENT, command=self.save_detected).pack(side="right")

    def save_detected(self):
        items = [f for var, f in self.choices if var.get()]
        items += detect.parse_lines(self.urls.get("1.0", "end"), "網站")
        items += detect.parse_lines(self.paths.get("1.0", "end"), "我嘅")
        detect.apply_to_config(self.app.cfg, items, self.close_var.get())
        self.finish(f"設定好喇 ✓ 啟動器有 {len(items)} 個掣")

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
    title = ""

    def __init__(self, app: "BaronHub"):
        super().__init__(app.content, fg_color="transparent")
        self.app = app
        ctk.CTkLabel(self, text=self.title, font=font(24, "bold"), anchor="w").pack(fill="x", padx=6, pady=(4, 12))

    def card(self, title: str | None = None) -> ctk.CTkFrame:
        frame = ctk.CTkFrame(self, corner_radius=12)
        frame.pack(fill="x", padx=6, pady=6)
        if title:
            ctk.CTkLabel(frame, text=title, font=font(16, "bold"), anchor="w").pack(fill="x", padx=14, pady=(10, 4))
        return frame

    def on_show(self) -> None:
        pass


class HomePage(Page):
    title = "主頁"

    def __init__(self, app):
        super().__init__(app)
        modes_card = self.card("一鍵模式")
        row = ctk.CTkFrame(modes_card, fg_color="transparent")
        row.pack(fill="x", padx=10, pady=(4, 6))
        for key, mode in app.cfg["modes"].items():
            ctk.CTkButton(row, text=f"{mode.get('icon', '')}  {mode['label']}", font=font(16, "bold"),
                          height=64, fg_color=ACCENT, hover_color="#6a4be0",
                          command=lambda k=key: app.apply_mode(k)).pack(side="left", expand=True, fill="x", padx=4)
        self.mode_status = ctk.CTkLabel(modes_card, text="", font=font(13), anchor="w", justify="left",
                                        text_color="gray70", wraplength=640)
        self.mode_status.pack(fill="x", padx=14, pady=(0, 10))

        stats = self.card("而家部機")
        grid = ctk.CTkFrame(stats, fg_color="transparent")
        grid.pack(fill="x", padx=10, pady=(0, 10))
        self.tiles: dict[str, tuple[ctk.CTkLabel, ctk.CTkProgressBar]] = {}
        for i, (key, name) in enumerate([("cpu", "CPU"), ("ram", "RAM"), ("gpu", "GPU 溫度"), ("disk", "C 盤已用")]):
            tile = ctk.CTkFrame(grid, corner_radius=10)
            tile.grid(row=0, column=i, padx=4, sticky="nsew")
            grid.grid_columnconfigure(i, weight=1)
            ctk.CTkLabel(tile, text=name, font=font(12), text_color="gray70").pack(anchor="w", padx=10, pady=(8, 0))
            value = ctk.CTkLabel(tile, text="–", font=font(22, "bold"))
            value.pack(anchor="w", padx=10)
            bar = ctk.CTkProgressBar(tile, height=6)
            bar.set(0)
            bar.pack(fill="x", padx=10, pady=(2, 10))
            self.tiles[key] = (value, bar)

        quick = self.card("快捷")
        qrow = ctk.CTkFrame(quick, fg_color="transparent")
        qrow.pack(fill="x", padx=10, pady=(0, 10))
        ctk.CTkButton(qrow, text="顯示／收埋浮窗", font=font(14), command=app.toggle_overlay).pack(side="left", padx=4)
        ctk.CTkButton(qrow, text="快速清理 C 盤", font=font(14), command=lambda: app.show_page("cleaner")).pack(side="left", padx=4)
        ctk.CTkButton(qrow, text="工作管理員", font=font(14),
                      command=lambda: modes.open_target("taskmgr.exe")).pack(side="left", padx=4)

    def update_stats(self, s: monitor.Snapshot) -> None:
        def put(key, text, frac, colour):
            label, bar = self.tiles[key]
            label.configure(text=text, text_color=colour)
            bar.set(max(0, min(1, frac)))
            bar.configure(progress_color=colour)
        put("cpu", f"{s.cpu_pct:.0f}%", s.cpu_pct / 100, level_colour(s.cpu_pct, 70, 90))
        put("ram", f"{s.ram_pct:.0f}%", s.ram_pct / 100, level_colour(s.ram_pct, 75, 90))
        t = s.gpu.temp_c
        put("gpu", f"{t:.0f}°C" if t is not None else "休眠中", (t or 0) / 100, level_colour(t, 75, 85))
        put("disk", f"{s.c_free_gb:.0f} GB 剩", s.c_used_pct / 100, level_colour(s.c_used_pct, 85, 93))


class LivePage(Page):
    title = "即時資訊"
    LHM_RELEASES = "https://github.com/LibreHardwareMonitor/LibreHardwareMonitor/releases"

    def __init__(self, app):
        super().__init__(app)
        mono = ctk.CTkFont(family="Consolas", size=13)

        cpu = self.card("CPU")
        self.cpu_line = ctk.CTkLabel(cpu, text="…", font=font(15), anchor="w", justify="left")
        self.cpu_line.pack(fill="x", padx=14)
        self.cores = ctk.CTkFrame(cpu, fg_color="transparent")
        self.cores.pack(fill="x", padx=10, pady=(4, 10))
        self.core_bars: list[tuple[ctk.CTkLabel, ctk.CTkProgressBar]] = []

        gpu = self.card("顯卡 (GPU)")
        self.gpu_line = ctk.CTkLabel(gpu, text="…", font=font(14), anchor="w", justify="left")
        self.gpu_line.pack(fill="x", padx=14, pady=(0, 10))

        mem = self.card("記憶體、硬碟、網絡")
        self.mem_line = ctk.CTkLabel(mem, text="…", font=font(14), anchor="w", justify="left")
        self.mem_line.pack(fill="x", padx=14)
        self.disk_box = ctk.CTkFrame(mem, fg_color="transparent")
        self.disk_box.pack(fill="x", padx=10, pady=(4, 10))
        self.disk_rows: dict[str, tuple[ctk.CTkLabel, ctk.CTkProgressBar]] = {}

        sysc = self.card("系統")
        self.sys_line = ctk.CTkLabel(sysc, text="…", font=font(14), anchor="w", justify="left")
        self.sys_line.pack(fill="x", padx=14, pady=(0, 10))

        top = self.card("最食資源嘅程式")
        self.top_text = ctk.CTkLabel(top, text="…", font=mono, anchor="w", justify="left")
        self.top_text.pack(fill="x", padx=14, pady=(0, 10))

        lhm = self.card("全部感應器（溫度、風扇、功耗、時脈）")
        self.lhm_hint = ctk.CTkFrame(lhm, fg_color="transparent")
        ctk.CTkLabel(self.lhm_hint, font=font(13), justify="left", anchor="w", wraplength=660, text=(
            "Windows 唔畀普通程式讀 CPU 溫度、風扇同功耗，要靠 LibreHardwareMonitor（免費、開源）：\n"
            "1. 下載 LibreHardwareMonitor，用「以系統管理員身分執行」開\n"
            "2. Options → Remote Web Server → Run（預設 port 8085）\n"
            "3. 想佢開機自動開：Options 剔 Start Minimized、Minimize To Tray、Run On Windows Startup\n"
            "開咗之後呢度會自動出晒所有數據，CPU 溫度亦會出埋喺上面同浮窗。")).pack(fill="x", padx=4)
        ctk.CTkButton(self.lhm_hint, text="去下載 LibreHardwareMonitor", font=font(13),
                      command=lambda: modes.open_target(self.LHM_RELEASES)).pack(anchor="w", padx=4, pady=8)
        self.lhm_text = ctk.CTkTextbox(lhm, height=320, font=mono, wrap="none")
        self.lhm_hint.pack(fill="x", padx=10, pady=(0, 10))
        self._lhm_shown = False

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
            label = ctk.CTkLabel(cell, text="", font=font(11), width=70, anchor="w")
            label.pack(side="left")
            bar = ctk.CTkProgressBar(cell, height=6)
            bar.pack(side="left", fill="x", expand=True)
            self.core_bars.append((label, bar))
        for c in range(cols):
            self.cores.grid_columnconfigure(c, weight=1)

    def update_live(self, live: sensors.Live):
        temp = f"{live.cpu_temp:.0f}°C" if live.cpu_temp is not None else "溫度：要開 LibreHardwareMonitor（睇下面）"
        mhz = f"{live.cpu_mhz / 1000:.2f} GHz" if live.cpu_mhz else ""
        self.cpu_line.configure(text=f"總使用率 {live.cpu_total:.0f}%　{mhz}　{temp}　（{live.cpu_count}）",
                                text_color=level_colour(live.cpu_temp, 80, 92) if live.cpu_temp else ("gray10", "gray90"))
        self._ensure_cores(len(live.cpu_cores))
        for i, ((label, bar), pct) in enumerate(zip(self.core_bars, live.cpu_cores)):
            label.configure(text=f"#{i:<2} {pct:3.0f}%")
            bar.set(pct / 100)
            bar.configure(progress_color=level_colour(pct, 70, 90))

        g = live.gpu
        if g:
            parts = [g.get("name", "GPU"),
                     f"溫度 {g['temperature.gpu']}°C" if "temperature.gpu" in g else "",
                     f"使用率 {g['utilization.gpu']}" if "utilization.gpu" in g else "",
                     f"VRAM {g.get('memory.used', '?')} / {g.get('memory.total', '?')}",
                     f"功耗 {g['power.draw']}" + (f" / 上限 {g['power.limit']}" if "power.limit" in g else "") if "power.draw" in g else "",
                     f"核心 {g['clocks.gr']}" if "clocks.gr" in g else "",
                     f"記憶體 {g['clocks.mem']}" if "clocks.mem" in g else "",
                     f"風扇 {g['fan.speed']}" if "fan.speed" in g else "",
                     f"狀態 {g['pstate']}（P8 = 慳電，P0 = 全速）" if "pstate" in g else ""]
            self.gpu_line.configure(text="\n".join(p for p in parts if p))
        else:
            self.gpu_line.configure(text="讀唔到 NVIDIA 顯卡（冇 nvidia-smi，或者獨顯休眠中）")

        used, total, pct = live.ram
        self.mem_line.configure(text=(
            f"RAM {used:.1f} / {total:.0f} GB（{pct:.0f}%）　虛擬記憶體 {live.swap[0]:.1f} GB\n"
            f"硬碟 讀 {live.disk_read_mb_s:.1f} MB/s　寫 {live.disk_write_mb_s:.1f} MB/s\n"
            f"網絡 ↓ {fmt_rate(live.net_down_kb_s)}　↑ {fmt_rate(live.net_up_kb_s)}"))
        for mount, used_gb, total_gb, dpct in live.disks:
            if mount not in self.disk_rows:
                row = ctk.CTkFrame(self.disk_box, fg_color="transparent")
                row.pack(fill="x", pady=1)
                label = ctk.CTkLabel(row, text="", font=font(13), width=260, anchor="w")
                label.pack(side="left")
                bar = ctk.CTkProgressBar(row, height=8)
                bar.pack(side="left", fill="x", expand=True, padx=6)
                self.disk_rows[mount] = (label, bar)
            label, bar = self.disk_rows[mount]
            label.configure(text=f"{mount}  {total_gb - used_gb:.0f} GB 剩 / {total_gb:.0f} GB")
            bar.set(dpct / 100)
            bar.configure(progress_color=level_colour(dpct, 85, 93))

        self.sys_line.configure(text=(
            (f"電池 {live.battery}\n" if live.battery else "") +
            f"開咗機 {live.uptime}　程式數目 {live.process_count}　"
            f"電源模式 {modes.POWER_LABELS.get(winapi.get_power_mode() or '', '–')}"))

        self.top_text.configure(text="\n".join(
            f"{name[:28]:<28} CPU {cpu:5.1f}%   RAM {ram:7.0f} MB" for name, cpu, ram in live.top) or "–")

        if live.lhm:
            if not self._lhm_shown:
                self.lhm_hint.pack_forget()
                self.lhm_text.pack(fill="x", padx=10, pady=(0, 10))
                self._lhm_shown = True
            self.lhm_text.configure(state="normal")
            self.lhm_text.delete("1.0", "end")
            self.lhm_text.insert("1.0", format_lhm(live.lhm))
            self.lhm_text.configure(state="disabled")
        elif self._lhm_shown:
            self.lhm_text.pack_forget()
            self.lhm_hint.pack(fill="x", padx=10, pady=(0, 10))
            self._lhm_shown = False


def fmt_rate(kb_s: float) -> str:
    return f"{kb_s / 1024:.1f} MB/s" if kb_s >= 1024 else f"{kb_s:.0f} KB/s"


LHM_CATEGORY_ORDER = ["Temperatures", "Fans", "Powers", "Clocks", "Voltages", "Load", "Data", "Throughput"]


def format_lhm(items: list[sensors.Sensor]) -> str:
    lines: list[str] = []
    by_hw: dict[str, list[sensors.Sensor]] = {}
    for s in items:
        by_hw.setdefault(s.hardware, []).append(s)
    for hw, rows in by_hw.items():
        lines.append(f"■ {hw}")
        rank = {c: i for i, c in enumerate(LHM_CATEGORY_ORDER)}
        for s in sorted(rows, key=lambda r: rank.get(r.category, 99)):
            extra = f"   (最低 {s.minimum} / 最高 {s.maximum})" if s.maximum else ""
            lines.append(f"   {s.category[:12]:<12} {s.name[:30]:<30} {s.value:>12}{extra}")
        lines.append("")
    return "\n".join(lines)


class CleanerPage(Page):
    title = "C 盤管家"

    def __init__(self, app):
        super().__init__(app)
        self.usage = ctk.CTkLabel(self.card(), text="", font=font(15), anchor="w")
        self.usage.pack(fill="x", padx=14, pady=(10, 4))
        self.usage_bar = ctk.CTkProgressBar(self.usage.master, height=10)
        self.usage_bar.pack(fill="x", padx=14, pady=(0, 12))

        box = self.card("揀要清嘅嘢")
        self.checks: dict[str, tuple[ctk.CTkCheckBox, ctk.CTkLabel]] = {}
        admin = winapi.is_admin()
        for t in cleaner.TARGETS:
            row = ctk.CTkFrame(box, fg_color="transparent")
            row.pack(fill="x", padx=10, pady=2)
            var = ctk.BooleanVar(value=not t.needs_admin)
            cb = ctk.CTkCheckBox(row, text=t.label, variable=var, font=font(14))
            if t.needs_admin and not admin:
                cb.configure(state="disabled")
                var.set(False)
            cb.pack(side="left")
            size = ctk.CTkLabel(row, text="…", font=font(13), text_color="gray70")
            size.pack(side="right", padx=6)
            cb.var = var  # type: ignore[attr-defined]
            self.checks[t.key] = (cb, size)
        if not admin:
            ctk.CTkLabel(box, text="（灰咗嘅項目要用「以系統管理員身分執行」開 Baron Hub 先清到）",
                         font=font(12), text_color="gray60", anchor="w").pack(fill="x", padx=14)
        btns = ctk.CTkFrame(box, fg_color="transparent")
        btns.pack(fill="x", padx=10, pady=10)
        ctk.CTkButton(btns, text="重新計", font=font(14), width=90, command=self.measure).pack(side="left", padx=4)
        self.clean_btn = ctk.CTkButton(btns, text="清理所選", font=font(14, "bold"), fg_color=ACCENT,
                                       command=self.clean)
        self.clean_btn.pack(side="left", padx=4)
        self.result = ctk.CTkLabel(btns, text="", font=font(13), text_color=OK)
        self.result.pack(side="left", padx=10)

        big = self.card("搵大檔案（自己決定刪唔刪）")
        brow = ctk.CTkFrame(big, fg_color="transparent")
        brow.pack(fill="x", padx=10)
        self.scan_btn = ctk.CTkButton(brow, text="掃描我嘅使用者資料夾", font=font(14), command=self.scan_big)
        self.scan_btn.pack(side="left", padx=4, pady=4)
        ctk.CTkButton(brow, text="打開 Downloads", font=font(14),
                      command=lambda: modes.open_target("%USERPROFILE%\\Downloads")).pack(side="left", padx=4)
        self.big_list = ctk.CTkFrame(big, fg_color="transparent")
        self.big_list.pack(fill="x", padx=10, pady=(4, 10))
        self._measured = False

    def on_show(self):
        total, used, free = cleaner.disk_usage()
        self.usage.configure(text=f"C 盤：已用 {cleaner.human(used)} / {cleaner.human(total)}，剩 {cleaner.human(free)}")
        self.usage_bar.set(used / total if total else 0)
        self.usage_bar.configure(progress_color=level_colour(used / total * 100 if total else 0, 85, 93))
        if not self._measured:
            self.measure()

    def measure(self):
        self._measured = True
        for _cb, size in self.checks.values():
            size.configure(text="計緊…")

        def work():
            for t in cleaner.TARGETS:
                n = cleaner.measure(t)
                self.app.call(lambda k=t.key, n=n: self.checks[k][1].configure(text=cleaner.human(n)))
        threading.Thread(target=work, daemon=True).start()

    def clean(self):
        chosen = [t for t in cleaner.TARGETS if self.checks[t.key][0].var.get()]
        if not chosen:
            return
        names = "\n".join("• " + t.label for t in chosen)
        if not messagebox.askyesno("確認清理", f"確定清走以下嘅嘢？\n\n{names}\n\n（一個鐘內用過嘅檔案會保留）"):
            return
        self.clean_btn.configure(state="disabled", text="清緊…")

        def work():
            freed = sum(cleaner.clean(t) for t in chosen)
            def done():
                self.clean_btn.configure(state="normal", text="清理所選")
                self.result.configure(text=f"清咗 {cleaner.human(freed)} ✓")
                self.on_show()
                self.measure()
            self.app.call(done)
        threading.Thread(target=work, daemon=True).start()

    def scan_big(self):
        self.scan_btn.configure(state="disabled", text="掃緊（可能要一兩分鐘）…")
        for w in self.big_list.winfo_children():
            w.destroy()

        def work():
            found = cleaner.biggest_files(Path.home(), top=15)
            self.app.call(lambda: self.show_big(found))
        threading.Thread(target=work, daemon=True).start()

    def show_big(self, found):
        self.scan_btn.configure(state="normal", text="再掃一次")
        if not found:
            ctk.CTkLabel(self.big_list, text="冇搵到超過 200 MB 嘅檔案", font=font(13)).pack(anchor="w")
        for size, path in found:
            row = ctk.CTkFrame(self.big_list, fg_color="transparent")
            row.pack(fill="x", pady=1)
            ctk.CTkLabel(row, text=f"{cleaner.human(size):>9}", font=ctk.CTkFont(family="Consolas", size=13),
                         width=90).pack(side="left")
            ctk.CTkLabel(row, text=path, font=font(12), anchor="w").pack(side="left", fill="x", expand=True)
            ctk.CTkButton(row, text="喺檔案總管顯示", width=110, font=font(12),
                          command=lambda p=path: show_in_explorer(p)).pack(side="right")


def show_in_explorer(path: str) -> None:
    if winapi.IS_WINDOWS:
        subprocess.Popen(["explorer", "/select,", path])


class LauncherPage(Page):
    title = "萬能啟動器"

    def __init__(self, app):
        super().__init__(app)
        top = ctk.CTkFrame(self, fg_color="transparent")
        top.pack(fill="x", padx=6)
        ctk.CTkButton(top, text="＋ 加程式／檔案", font=font(14), command=self.add_file).pack(side="left", padx=4)
        ctk.CTkButton(top, text="＋ 加資料夾", font=font(14), command=self.add_folder).pack(side="left", padx=4)
        ctk.CTkButton(top, text="＋ 加網址", font=font(14), command=self.add_url).pack(side="left", padx=4)
        self.groups = ctk.CTkFrame(self, fg_color="transparent")
        self.groups.pack(fill="x")
        self.render()

    def render(self):
        for w in self.groups.winfo_children():
            w.destroy()
        if not self.app.cfg["launcher"]:
            empty = ctk.CTkFrame(self.groups, corner_radius=12)
            empty.pack(fill="x", padx=6, pady=6)
            ctk.CTkLabel(empty, text="啟動器仲係空嘅。用上面嘅掣加，或者去「設定」匯入設定檔／重新自動偵測。",
                         font=font(14), wraplength=600).pack(padx=14, pady=16)
            return
        for gi, group in enumerate(self.app.cfg["launcher"]):
            card = ctk.CTkFrame(self.groups, corner_radius=12)
            card.pack(fill="x", padx=6, pady=6)
            ctk.CTkLabel(card, text=group["group"], font=font(16, "bold"), anchor="w").pack(fill="x", padx=14, pady=(10, 4))
            grid = ctk.CTkFrame(card, fg_color="transparent")
            grid.pack(fill="x", padx=10, pady=(0, 10))
            for i, item in enumerate(group["items"]):
                btn = ctk.CTkButton(grid, text=item["name"], font=font(14), height=44,
                                    command=lambda t=item["target"]: self.launch(t))
                btn.grid(row=i // 4, column=i % 4, padx=4, pady=4, sticky="ew")
                btn.bind("<Button-3>", lambda e, g=gi, n=i: self.remove(g, n))
            for c in range(4):
                grid.grid_columnconfigure(c, weight=1)
        ctk.CTkLabel(self.groups, text="（右撳按鈕可以刪除）", font=font(12), text_color="gray60").pack(anchor="w", padx=12)

    def launch(self, target):
        try:
            modes.open_target(target)
        except OSError as exc:
            messagebox.showerror("開唔到", f"{target}\n\n{exc}")

    def _add(self, name: str, target: str):
        launcher = self.app.cfg["launcher"]
        custom = next((g for g in launcher if g["group"] == "自訂"), None)
        if custom is None:
            custom = {"group": "自訂", "items": []}
            launcher.append(custom)
        custom["items"].append({"name": name, "target": target})
        self.app.cfg["launcher"] = launcher
        self.render()

    def add_file(self):
        path = filedialog.askopenfilename(title="揀程式或者檔案")
        if path:
            self._add(Path(path).stem, os.path.normpath(path))

    def add_folder(self):
        path = filedialog.askdirectory(title="揀資料夾")
        if path:
            self._add(Path(path).name or path, os.path.normpath(path))

    def add_url(self):
        url = ctk.CTkInputDialog(title="加網址", text="網址（https://…）").get_input()
        if not url:
            return
        if "://" not in url:
            url = "https://" + url
        name = ctk.CTkInputDialog(title="加網址", text="改個名").get_input() or url
        self._add(name, url)

    def remove(self, gi, n):
        launcher = self.app.cfg["launcher"]
        item = launcher[gi]["items"][n]
        if messagebox.askyesno("刪除", f"喺啟動器刪除「{item['name']}」？（唔會刪到個程式本身）"):
            del launcher[gi]["items"][n]
            self.app.cfg["launcher"] = launcher
            self.render()


class StartupPage(Page):
    title = "開機助手"

    def __init__(self, app):
        super().__init__(app)
        info = self.card()
        ctk.CTkLabel(info, font=font(13), justify="left", anchor="w", wraplength=660, text=(
            "將唔急嘅程式由「一開機就開」改做「開機後延遲幾十秒先開」，部機會快啲用得。\n"
            "要 Baron Hub 本身設定咗開機自動啟動，延遲啟動先會生效。")).pack(fill="x", padx=14, pady=10)
        self.now_box = self.card("而家一開機就會開")
        self.delayed_box = self.card("延遲啟動（由 Baron Hub 負責）")
        self.lists = []

    def on_show(self):
        for w in self.lists:
            w.destroy()
        self.lists = []
        items = startup.list_items()
        if not winapi.IS_WINDOWS:
            items = []
        for item in items:
            row = ctk.CTkFrame(self.now_box, fg_color="transparent")
            row.pack(fill="x", padx=10, pady=2)
            self.lists.append(row)
            ctk.CTkLabel(row, text=item.name, font=font(14), anchor="w").pack(side="left")
            if item.movable:
                ctk.CTkButton(row, text="改做延遲", width=90, font=font(12),
                              command=lambda it=item: self.delay(it)).pack(side="right")
            else:
                ctk.CTkLabel(row, text="全機項目，請用工作管理員", font=font(12), text_color="gray60").pack(side="right")
        if not items:
            row = ctk.CTkLabel(self.now_box, text="（冇搵到）", font=font(13), text_color="gray60")
            row.pack(anchor="w", padx=14, pady=4)
            self.lists.append(row)
        for entry in self.app.cfg["delayed_startup"]:
            row = ctk.CTkFrame(self.delayed_box, fg_color="transparent")
            row.pack(fill="x", padx=10, pady=2)
            self.lists.append(row)
            ctk.CTkLabel(row, text=entry["name"], font=font(14), anchor="w").pack(side="left")
            ctk.CTkButton(row, text="還原", width=70, font=font(12),
                          command=lambda e=entry: self.restore(e)).pack(side="right")
        pad = ctk.CTkLabel(self.delayed_box, text=f"開機後 {self.app.cfg['startup_delay_s']} 秒開始，"
                           f"每個相隔 {self.app.cfg['startup_gap_s']} 秒（可以喺設定改）",
                           font=font(12), text_color="gray60")
        pad.pack(anchor="w", padx=14, pady=(2, 10))
        self.lists.append(pad)

    def delay(self, item):
        try:
            startup.delay_item(item, self.app.cfg)
            if not startup.autostart_enabled():
                startup.set_autostart(True)
        except (OSError, ValueError) as exc:
            messagebox.showerror("做唔到", str(exc))
        self.on_show()
        self.app.settings_page.sync()

    def restore(self, entry):
        try:
            startup.restore_item(entry, self.app.cfg)
        except OSError as exc:
            messagebox.showerror("做唔到", str(exc))
        self.on_show()


class SettingsPage(Page):
    title = "設定"

    def __init__(self, app):
        super().__init__(app)
        c = self.card("一般")
        self.autostart = ctk.CTkSwitch(c, text="開機自動啟動 Baron Hub（縮埋喺工作列右下角）", font=font(14),
                                       command=lambda: startup.set_autostart(bool(self.autostart.get())))
        self.autostart.pack(anchor="w", padx=14, pady=6)
        self.overlay_start = ctk.CTkSwitch(c, text="一開就顯示浮窗", font=font(14),
                                           command=lambda: self._set("overlay_on_start", bool(self.overlay_start.get())))
        self.overlay_start.pack(anchor="w", padx=14, pady=6)
        self.auto_cool = ctk.CTkSwitch(c, text="GPU 太熱自動轉返「平衡」電源模式", font=font(14),
                                       command=lambda: self._set("auto_cool", bool(self.auto_cool.get())))
        self.auto_cool.pack(anchor="w", padx=14, pady=6)

        n = self.card("數值")
        self.entries = {}
        for key, label in [("low_space_gb", "C 盤剩低過幾多 GB 就提我"),
                           ("auto_cool_temp_c", "GPU 幾多 °C 算太熱"),
                           ("startup_delay_s", "開機後幾多秒先開延遲程式"),
                           ("startup_gap_s", "延遲程式之間相隔幾多秒")]:
            row = ctk.CTkFrame(n, fg_color="transparent")
            row.pack(fill="x", padx=14, pady=3)
            ctk.CTkLabel(row, text=label, font=font(14)).pack(side="left")
            e = ctk.CTkEntry(row, width=80, font=font(14))
            e.pack(side="right")
            e.bind("<FocusOut>", lambda _e, k=key, w=e: self._set_num(k, w))
            e.bind("<Return>", lambda _e, k=key, w=e: self._set_num(k, w))
            self.entries[key] = e

        adv = self.card("進階")
        ctk.CTkLabel(adv, font=font(13), justify="left", anchor="w", wraplength=660, text=(
            "模式入面要關／開邊啲程式、刷新率等等，可以直接改設定檔（JSON）。改完撳「重新載入」。"
        )).pack(fill="x", padx=14)
        row = ctk.CTkFrame(adv, fg_color="transparent")
        row.pack(fill="x", padx=10, pady=10)
        ctk.CTkButton(row, text="匯入設定檔", font=font(14), command=self.import_file).pack(side="left", padx=4)
        ctk.CTkButton(row, text="匯出設定檔", font=font(14), command=self.export_file).pack(side="left", padx=4)
        ctk.CTkButton(row, text="重新設定（自動偵測）", font=font(14),
                      command=lambda: SetupWizard(app)).pack(side="left", padx=4)
        row = ctk.CTkFrame(adv, fg_color="transparent")
        row.pack(fill="x", padx=10, pady=(0, 10))
        ctk.CTkButton(row, text="打開設定檔", font=font(14),
                      command=lambda: modes.open_target(str(app.cfg.path))).pack(side="left", padx=4)
        ctk.CTkButton(row, text="重新載入", font=font(14), command=app.reload).pack(side="left", padx=4)
        ctk.CTkLabel(self, text=f"Baron Hub v{__version__}", font=font(12), text_color="gray50").pack(pady=8)
        self.sync()

    def _set(self, key, value):
        self.app.cfg[key] = value

    def import_file(self):
        path = filedialog.askopenfilename(title="揀設定檔", filetypes=[("JSON", "*.json"), ("全部", "*.*")])
        if not path:
            return
        try:
            self.app.cfg.import_file(Path(path))
        except ValueError as exc:
            messagebox.showerror("設定檔有問題", str(exc))
            return
        self.app.refresh_pages()
        messagebox.showinfo("Baron Hub", "已匯入 ✓ 模式掣同工作列選單要重開 Baron Hub 先更新。")

    def export_file(self):
        path = filedialog.asksaveasfilename(title="匯出設定檔", defaultextension=".json",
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
        for switch, on in [(self.autostart, startup.autostart_enabled()),
                           (self.overlay_start, cfg["overlay_on_start"]),
                           (self.auto_cool, cfg["auto_cool"])]:
            switch.select() if on else switch.deselect()
        for key, e in self.entries.items():
            e.delete(0, "end")
            e.insert(0, str(cfg[key]))


# ==========================================================================
# Main window
# ==========================================================================
class BaronHub(ctk.CTk):
    def __init__(self, cfg: Config, start_hidden: bool = False):
        ctk.set_appearance_mode(cfg["theme"])
        super().__init__()
        self.cfg = cfg
        self.jobs: queue.Queue = queue.Queue()
        self.stop = threading.Event()
        self.title("Baron Hub")
        self.geometry("980x660")
        self.minsize(820, 540)
        self.protocol("WM_DELETE_WINDOW", self.hide_window)  # close = hide to tray
        self.shown = True  # read by the polling thread, which must not call Tk

        side = ctk.CTkFrame(self, width=190, corner_radius=0)
        side.pack(side="left", fill="y")
        ctk.CTkLabel(side, text="Baron Hub", font=font(22, "bold"), text_color=ACCENT).pack(padx=16, pady=(20, 2))
        ctk.CTkLabel(side, text="多合一助手", font=font(12), text_color="gray60").pack(pady=(0, 16))
        self.content = ctk.CTkFrame(self, fg_color="transparent")
        self.content.pack(side="left", fill="both", expand=True, padx=12, pady=12)

        self.home = HomePage(self)
        self.settings_page = SettingsPage(self)
        self.pages: dict[str, Page] = {
            "home": self.home,
            "live": LivePage(self),
            "cleaner": CleanerPage(self),
            "launcher": LauncherPage(self),
            "startup": StartupPage(self),
            "settings": self.settings_page,
        }
        self.nav: dict[str, ctk.CTkButton] = {}
        for key, label in [("home", "🏠  主頁"), ("live", "📈  即時資訊"), ("cleaner", "🧹  C 盤管家"), ("launcher", "🚀  啟動器"),
                           ("startup", "⏱  開機助手"), ("settings", "⚙  設定")]:
            b = ctk.CTkButton(side, text=label, anchor="w", font=font(15), height=40, fg_color="transparent",
                              text_color=("gray10", "gray90"), hover_color=("gray75", "gray25"),
                              command=lambda k=key: self.show_page(k))
            b.pack(fill="x", padx=10, pady=2)
            self.nav[key] = b
        self.current = None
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

    # -- threading helpers -------------------------------------------------
    def call(self, fn) -> None:
        """Run `fn` on the Tk thread (safe from any thread)."""
        self.jobs.put(fn)

    def _drain_jobs(self):
        try:
            while True:
                self.jobs.get_nowait()()
        except queue.Empty:
            pass
        if not self.stop.is_set():
            self.after(100, self._drain_jobs)

    # -- navigation ---------------------------------------------------------
    def show_page(self, key: str) -> None:
        if self.current:
            self.pages[self.current].pack_forget()
            self.nav[self.current].configure(fg_color="transparent")
        self.pages[key].pack(fill="both", expand=True)
        self.nav[key].configure(fg_color=ACCENT)
        self.current = key
        self.pages[key].on_show()

    def hide_window(self):
        self.shown = False
        self.withdraw()

    def show_window(self):
        self.shown = True
        self.deiconify()
        self.lift()
        self.focus_force()

    def reload(self):
        self.cfg.load()
        self.refresh_pages()
        messagebox.showinfo("Baron Hub", "設定已重新載入。模式掣同工作列選單要重開 Baron Hub 先更新。")

    def refresh_pages(self):
        self.pages["launcher"].render()
        self.settings_page.sync()

    # -- features -----------------------------------------------------------
    def apply_mode(self, key: str) -> None:
        mode = self.cfg["modes"][key]
        self.home.mode_status.configure(text=f"切換緊{mode['label']}…")

        def work():
            log = modes.apply_mode(mode)
            text = f"✓ 已轉{mode['label']}：" + "；".join(log or ["冇嘢要改"])
            self.call(lambda: self.home.mode_status.configure(text=text))
            self.notify(f"已轉{mode['label']}")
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
            live_page = self.current == "live" and self.shown
            visible = self.overlay is not None or live_page or (self.current == "home" and self.shown)
            snap = monitor.snapshot(with_gpu=visible or self.cfg["auto_cool"])
            if live_page:
                live = collector.collect()
                self.call(lambda l=live: self.pages["live"].update_live(l))
            if self.overlay is not None:
                temp = None
                lhm = sensors.read_lhm(self.cfg["lhm_url"], timeout=0.5)
                if lhm:
                    temp = sensors.cpu_temp(lhm)
                self.call(lambda s=snap, t=temp: self.overlay and self.overlay.show(s, t))
            if self.current == "home":
                self.call(lambda s=snap: self.home.update_stats(s))
            self._check_alerts(snap)
            if self.tray:
                self.tray.title = f"Baron Hub · C: 剩 {snap.c_free_gb:.0f} GB"
            self.stop.wait(2 if visible else 15)

    def _check_alerts(self, snap: monitor.Snapshot):
        now = time.time()
        if snap.c_free_gb < self.cfg["low_space_gb"] and now - self._last_low_warn > 3600:
            self._last_low_warn = now
            self.notify(f"C 盤只剩 {snap.c_free_gb:.1f} GB，打開「C 盤管家」清下啦")
        t = snap.gpu.temp_c
        if self.cfg["auto_cool"] and t is not None and t >= self.cfg["auto_cool_temp_c"]:
            self._hot_since = self._hot_since or now
            if now - self._hot_since >= self.cfg["auto_cool_seconds"] and winapi.get_power_mode() == "best_performance":
                winapi.set_power_mode("balanced")
                self.notify(f"GPU {t:.0f}°C 太熱，已轉返「平衡」電源模式")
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
            from PIL import Image, ImageDraw
        except ImportError:
            return
        img = Image.new("RGBA", (64, 64), (0, 0, 0, 0))
        d = ImageDraw.Draw(img)
        d.rounded_rectangle((2, 2, 62, 62), radius=14, fill=ACCENT)
        d.rectangle((16, 14, 48, 22), fill="white")
        d.rectangle((28, 14, 36, 52), fill="white")

        def ui(fn):
            return lambda icon, item: self.call(fn)

        mode_items = [pystray.MenuItem(f"{m.get('icon', '')} {m['label']}", ui(lambda k=k: self.apply_mode(k)))
                      for k, m in self.cfg["modes"].items()]
        menu = pystray.Menu(
            pystray.MenuItem("打開 Baron Hub", ui(self.show_window), default=True),
            pystray.MenuItem("模式", pystray.Menu(*mode_items)),
            pystray.MenuItem("顯示／收埋浮窗", ui(self.toggle_overlay)),
            pystray.MenuItem("C 盤管家", ui(lambda: (self.show_window(), self.show_page("cleaner")))),
            pystray.Menu.SEPARATOR,
            pystray.MenuItem("退出", ui(self.quit_app)),
        )
        self.tray = pystray.Icon("BaronHub", img, "Baron Hub", menu)
        try:
            self.tray.run_detached()
        except Exception:
            self.tray = None

    def quit_app(self):
        self.stop.set()
        if self.tray:
            self.tray.stop()
        self.destroy()


def _single_instance() -> bool:
    """True if no other Baron Hub is running (Windows named mutex)."""
    if not winapi.IS_WINDOWS:
        return True
    import ctypes
    ctypes.windll.kernel32.CreateMutexW(None, False, "Local\\BaronHubSingleton")
    return ctypes.windll.kernel32.GetLastError() != 183  # ERROR_ALREADY_EXISTS


def main(argv: list[str] | None = None) -> int:
    argv = argv or []
    if not _single_instance():
        return 0
    if winapi.IS_WINDOWS:
        try:  # sharp text on high-DPI screens
            import ctypes
            ctypes.windll.shcore.SetProcessDpiAwareness(2)
        except (AttributeError, OSError):
            pass
    cfg = Config()
    at_login = "--startup" in argv
    app = BaronHub(cfg, start_hidden=at_login or "--hidden" in argv)
    if at_login and cfg["delayed_startup"]:
        threading.Thread(target=startup.run_delayed, args=(cfg, app.stop.is_set), daemon=True).start()
    app.mainloop()
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
