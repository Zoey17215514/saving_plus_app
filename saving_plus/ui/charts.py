"""Simple charts drawn on a tk Canvas (no matplotlib needed)."""

import calendar
import tkinter as tk

import customtkinter as ctk

from ..config import CARD, CARD_ALT, CHART_COLORS, C_EXPENSE, C_INCOME, MUTED, TEXT
from ..utils import abbreviate
from .theme import F, resolve


class DonutChart(ctk.CTkFrame):
    """Ring chart with a title/value in the middle. Rows = [(label, value)]."""

    def __init__(self, master, size=230, thickness=30):
        super().__init__(master, fg_color="transparent")
        self.size, self.thickness = size, thickness
        self.rows, self.center_title, self.center_value = [], "", ""
        self.canvas = tk.Canvas(self, width=size, height=size, highlightthickness=0)
        self.canvas.pack()

    def set_data(self, rows, center_title="", center_value=""):
        self.rows, self.center_title, self.center_value = rows, center_title, center_value
        self.redraw()

    def redraw(self):
        c, s, t = self.canvas, self.size, self.thickness
        c.delete("all")
        c.configure(bg=resolve(CARD))
        pad = t / 2 + 4
        box = (pad, pad, s - pad, s - pad)
        total = sum(v for _, v in self.rows)
        if total <= 0:
            c.create_oval(*box, outline=resolve(CARD_ALT), width=t)
        else:
            start = 90.0
            for i, (_, value) in enumerate(self.rows):
                extent = -value / total * 360
                if len(self.rows) == 1:
                    extent = -359.99
                c.create_arc(*box, start=start, extent=extent, style="arc",
                             outline=CHART_COLORS[i % len(CHART_COLORS)], width=t)
                start += extent
        c.create_text(s / 2, s / 2 - 12, text=self.center_title, fill=resolve(MUTED),
                      font=F("small"))
        c.create_text(s / 2, s / 2 + 10, text=self.center_value, fill=resolve(TEXT),
                      font=F("h2"))


class TrendChart(ctk.CTkFrame):
    """Income vs expense bars for the last few months.
    Rows = [(month_key, year, month, income, expense)]."""

    def __init__(self, master, height=210):
        super().__init__(master, fg_color="transparent")
        self.rows = []
        self.canvas = tk.Canvas(self, height=height, highlightthickness=0)
        self.canvas.pack(fill="both", expand=True)
        self.canvas.bind("<Configure>", lambda e: self.redraw())

    def set_data(self, rows):
        self.rows = rows
        self.redraw()

    def redraw(self):
        c = self.canvas
        c.delete("all")
        c.configure(bg=resolve(CARD))
        w, h = c.winfo_width(), c.winfo_height()
        if w < 50 or not self.rows:
            return
        top, bottom, side = 40, 26, 10
        base = h - bottom
        peak = max([max(r[3], r[4]) for r in self.rows] + [1])
        group = (w - 2 * side) / len(self.rows)
        bar = min(group * 0.28, 34)
        # legend
        c.create_oval(side, 6, side + 8, 14, fill=resolve(C_INCOME), outline="")
        c.create_text(side + 12, 10, text="Income", anchor="w", fill=resolve(MUTED), font=F("small"))
        c.create_oval(side + 70, 6, side + 78, 14, fill=resolve(C_EXPENSE), outline="")
        c.create_text(side + 82, 10, text="Expense", anchor="w", fill=resolve(MUTED), font=F("small"))
        c.create_line(side, base, w - side, base, fill=resolve(CARD_ALT), width=2)
        for i, (_, _, month, inc, exp) in enumerate(self.rows):
            cx = side + group * (i + 0.5)
            for j, (value, color) in enumerate(((inc, C_INCOME), (exp, C_EXPENSE))):
                x0 = cx - bar - 2 if j == 0 else cx + 2
                height = (base - top) * value / peak
                if value > 0:
                    c.create_rectangle(x0, base - max(height, 2), x0 + bar, base,
                                       fill=resolve(color), outline="")
                    if len(self.rows) <= 8:
                        c.create_text(x0 + bar / 2, base - max(height, 2) - 8,
                                      text=abbreviate(value), fill=resolve(MUTED),
                                      font=F("small"))
            c.create_text(cx, base + 13, text=calendar.month_abbr[month],
                          fill=resolve(MUTED), font=F("small"))
