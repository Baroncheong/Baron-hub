"""A small live line chart, drawn on a plain Tk canvas so it costs almost
nothing to redraw every second."""

from __future__ import annotations

import tkinter as tk

import customtkinter as ctk

from baron_hub import i18n, theme


NOW = {"en": "now", "zh_Hant": "而家", "zh_Hans": "现在"}
MIN = {"en": "min", "zh_Hant": "分鐘", "zh_Hans": "分钟"}


class LineChart(ctk.CTkFrame):
    """Draws a few series that share one y axis.

    series: list of (label, colour, values) where values may hold None for
    gaps (no reading at that moment)."""

    def __init__(self, master, title: str, unit: str, y_max: float | None = 100, height: int = 150,
                 empty_text: str = ""):
        super().__init__(master, fg_color="transparent")
        self.title, self.unit, self.fixed_max, self.empty_text = title, unit, y_max, empty_text
        head = ctk.CTkFrame(self, fg_color="transparent")
        head.pack(fill="x")
        ctk.CTkLabel(head, text=title, font=theme.font(14, "bold"), text_color=theme.TEXT).pack(side="left")
        self.legend = ctk.CTkLabel(head, text="", font=theme.font(13), text_color=theme.SUBTEXT)
        self.legend.pack(side="right")
        self.canvas = tk.Canvas(self, height=height, highlightthickness=0, bd=0)
        self.canvas.pack(fill="x", pady=(4, 0))
        self.canvas.bind("<Configure>", lambda e: self.redraw())
        self._series: list[tuple[str, str, list]] = []

    def set(self, series: list[tuple[str, str, list]]) -> None:
        self._series = series
        parts = []
        for label, _colour, values in series:
            last = next((v for v in reversed(values) if v is not None), None)
            parts.append(f"{label} {last:.0f}{self.unit}" if last is not None else f"{label} –")
        self.legend.configure(text="    ".join(parts))
        self.redraw()

    def redraw(self) -> None:
        c = self.canvas
        c.delete("all")
        c.configure(bg=theme.pick(theme.CARD))
        w, h = c.winfo_width(), c.winfo_height()
        if w < 20 or h < 20:
            return
        left, right, top, bottom = 34, 6, 6, 16
        pw, ph = w - left - right, h - top - bottom
        values = [v for _l, _c, vals in self._series for v in vals if v is not None]
        y_max = self.fixed_max or max(10.0, (max(values) if values else 10) * 1.2)
        grid, faint = theme.pick(theme.GRID), theme.pick(theme.FAINT)
        font = (theme.font(10).cget("family"), 9)
        for i in range(5):
            y = top + ph * i / 4
            c.create_line(left, y, w - right, y, fill=grid)
            c.create_text(left - 4, y, text=f"{y_max * (4 - i) / 4:.0f}", anchor="e", fill=faint, font=font)
        n = max((len(vals) for _l, _c, vals in self._series), default=0)
        if n:
            lang = i18n.language()
            c.create_text(left, h - 2, text=f"-{n // 60} {MIN[lang]}" if n >= 60 else f"-{n}s", anchor="sw",
                          fill=faint, font=font)
            c.create_text(w - right, h - 2, text=NOW[lang], anchor="se", fill=faint, font=font)
        if not values:
            if self.empty_text:
                c.create_text(left + pw / 2, top + ph / 2, text=self.empty_text, fill=faint,
                              font=(font[0], 11), width=pw - 20, justify="center")
            return
        for _label, colour, vals in self._series:
            step = pw / max(len(vals) - 1, 1)
            run: list[float] = []
            for i, v in enumerate(vals):
                if v is None:
                    if len(run) >= 4:
                        c.create_line(*run, fill=colour, width=2, smooth=False)
                    run = []
                    continue
                v = min(max(v, 0), y_max)
                run += [left + i * step, top + ph * (1 - v / y_max)]
            if len(run) >= 4:
                c.create_line(*run, fill=colour, width=2)
            elif len(run) == 2:
                c.create_oval(run[0] - 2, run[1] - 2, run[0] + 2, run[1] + 2, fill=colour, outline=colour)
