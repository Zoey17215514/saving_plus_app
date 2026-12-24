"""Stats page: donut + ranked category list for expenses or income."""

import customtkinter as ctk

from ..config import CHART_COLORS, EXPENSE, INCOME, MUTED, C_EXPENSE, C_INCOME
from ..utils import format_money, month_key, top_n
from .charts import DonutChart
from .theme import F
from .widgets import Card, Page, empty_label


class StatsPage(Page):
    def __init__(self, master, app):
        super().__init__(master, app)
        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(1, weight=1)

        self.kind = ctk.CTkSegmentedButton(self, values=[EXPENSE, INCOME],
                                           command=lambda v: self.refresh(), height=32)
        self.kind.set(EXPENSE)
        self.kind.grid(row=0, column=0, columnspan=2, sticky="w", pady=(0, 10))

        left = Card(self, width=300)
        left.grid(row=1, column=0, sticky="ns", padx=(0, 12))
        left.pack_propagate(False)
        self.donut = DonutChart(left, size=240, thickness=34)
        self.donut.pack(pady=(30, 10))
        self.caption = ctk.CTkLabel(left, text="", font=F("body"), text_color=MUTED)
        self.caption.pack()

        right = Card(self)
        right.grid(row=1, column=1, sticky="nsew")
        self.list = ctk.CTkScrollableFrame(right, fg_color="transparent")
        self.list.pack(fill="both", expand=True, padx=8, pady=8)
        self.list.grid_columnconfigure(1, weight=1)

    def refresh(self):
        app = self.app
        kind = self.kind.get()
        rows = app.db.by_category(month_key(app.year, app.month), kind)
        total = sum(v for _, v in rows)
        color = C_EXPENSE if kind == EXPENSE else C_INCOME

        self.donut.set_data(top_n(rows, 9), f"Total {kind.lower()}",
                            format_money(total, app.currency))
        self.caption.configure(text=f"{len(rows)} categories this month")
        for w in self.list.winfo_children():
            w.destroy()
        if not rows:
            empty_label(self.list, f"No {kind.lower()} recorded this month.").grid(
                row=0, column=0, columnspan=3, pady=40)
            return
        shown = top_n(rows, 9)
        for i, (name, value) in enumerate(shown):
            pct = value / total
            ctk.CTkLabel(self.list, text="●", font=F("body"),
                         text_color=CHART_COLORS[i % len(CHART_COLORS)], width=22).grid(
                row=i * 2, column=0, pady=(10, 0))
            ctk.CTkLabel(self.list, text=f"{name}   {pct:.0%}", font=F("bold"),
                         anchor="w").grid(row=i * 2, column=1, sticky="we", pady=(10, 0))
            ctk.CTkLabel(self.list, text=format_money(value, app.currency), font=F("bold"),
                         text_color=color, anchor="e").grid(row=i * 2, column=2, padx=14,
                                                            pady=(10, 0))
            bar = ctk.CTkProgressBar(self.list, height=8,
                                     progress_color=CHART_COLORS[i % len(CHART_COLORS)])
            bar.set(pct)
            bar.grid(row=i * 2 + 1, column=1, columnspan=2, sticky="we", padx=(0, 14))
