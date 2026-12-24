"""Dashboard: month summary, 6-month trend, spending donut, recent transactions."""

import customtkinter as ctk

from ..config import C_EXPENSE, C_INCOME, EXPENSE, MUTED, TEXT
from ..utils import format_money, month_key, top_n
from .charts import DonutChart, TrendChart
from .theme import F
from .widgets import Card, Page, StatCard, TxRow, empty_label


class DashboardPage(Page):
    def __init__(self, master, app):
        super().__init__(master, app)
        self.grid_columnconfigure((0, 1, 2), weight=1, uniform="col")
        self.grid_rowconfigure(1, weight=3)
        self.grid_rowconfigure(2, weight=2)

        self.income = StatCard(self, "Income", C_INCOME)
        self.expense = StatCard(self, "Expense", C_EXPENSE)
        self.balance = StatCard(self, "Balance", TEXT)
        self.income.grid(row=0, column=0, sticky="we", padx=(0, 8), pady=(0, 12))
        self.expense.grid(row=0, column=1, sticky="we", padx=8, pady=(0, 12))
        self.balance.grid(row=0, column=2, sticky="we", padx=(8, 0), pady=(0, 12))

        trend_card = Card(self)
        trend_card.grid(row=1, column=0, columnspan=2, sticky="nsew", padx=(0, 8), pady=(0, 12))
        ctk.CTkLabel(trend_card, text="Last 6 months", font=F("h2"), anchor="w").pack(
            fill="x", padx=18, pady=(14, 0))
        self.trend = TrendChart(trend_card)
        self.trend.pack(fill="both", expand=True, padx=12, pady=(4, 12))

        donut_card = Card(self)
        donut_card.grid(row=1, column=2, sticky="nsew", padx=(8, 0), pady=(0, 12))
        ctk.CTkLabel(donut_card, text="Where your money goes", font=F("h2"), anchor="w").pack(
            fill="x", padx=18, pady=(14, 0))
        self.donut = DonutChart(donut_card, size=150, thickness=22)
        self.donut.pack(pady=(6, 4))
        self.legend = ctk.CTkFrame(donut_card, fg_color="transparent")
        self.legend.pack(fill="x", padx=18, pady=(0, 12))

        recent_card = Card(self)
        recent_card.grid(row=2, column=0, columnspan=3, sticky="nsew")
        head = ctk.CTkFrame(recent_card, fg_color="transparent")
        head.pack(fill="x", padx=18, pady=(12, 0))
        ctk.CTkLabel(head, text="Recent transactions", font=F("h2")).pack(side="left")
        ctk.CTkButton(head, text="See all", width=70, height=26, fg_color="transparent",
                      text_color=("#2f6fed", "#4c86ff"), hover=False,
                      command=lambda: app.show("Transactions")).pack(side="right")
        self.recent = ctk.CTkFrame(recent_card, fg_color="transparent")
        self.recent.pack(fill="both", expand=True, padx=4, pady=(0, 6))

    def refresh(self):
        app, db = self.app, self.app.db
        mk = month_key(app.year, app.month)
        inc, exp = db.totals(mk)
        cur = app.currency
        self.income.set(format_money(inc, cur))
        self.expense.set(format_money(exp, cur))
        net = inc - exp
        self.balance.set(format_money(net, cur), C_INCOME if net >= 0 else C_EXPENSE)

        self.trend.set_data(db.trend(app.year, app.month, 6))

        rows = top_n(db.by_category(mk, EXPENSE), 3)
        self.donut.set_data(rows, "Spent", format_money(exp, cur))
        for w in self.legend.winfo_children():
            w.destroy()
        from ..config import CHART_COLORS
        total = sum(v for _, v in rows) or 1
        for i, (name, value) in enumerate(rows):
            line = ctk.CTkFrame(self.legend, fg_color="transparent")
            line.pack(fill="x", pady=0)
            ctk.CTkLabel(line, text="●", text_color=CHART_COLORS[i % len(CHART_COLORS)],
                         width=16, font=F("small")).pack(side="left")
            ctk.CTkLabel(line, text=name, font=F("small"), anchor="w").pack(side="left")
            ctk.CTkLabel(line, text=f"{value / total:.0%}", font=F("small"),
                         text_color=MUTED).pack(side="right")
        if not rows:
            empty_label(self.legend, "No spending yet").pack()

        for w in self.recent.winfo_children():
            w.destroy()
        txs = db.month_tx(mk)[:4]
        if not txs:
            empty_label(self.recent, "No transactions this month. Click “+ Add” to start.").pack(
                pady=20)
        for tx in txs:
            row = TxRow(self.recent, tx, cur, on_click=app.edit_tx)
            row.pack(fill="x")
