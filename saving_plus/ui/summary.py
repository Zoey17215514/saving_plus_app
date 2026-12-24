"""Summary page: a whole year at a glance (like Money Manager's 'Summary' tab)."""

import calendar
import tkinter as tk

import customtkinter as ctk

from ..config import CARD, CARD_ALT, C_EXPENSE, C_INCOME, MUTED, TEXT
from ..utils import format_money
from .charts import TrendChart
from .theme import F, resolve
from .widgets import Card, Page, StatCard, bind_click


class SummaryPage(Page):
    def __init__(self, master, app):
        super().__init__(master, app)
        self.year = app.year
        self.grid_columnconfigure(0, weight=1)
        self.grid_columnconfigure(1, weight=0)
        self.grid_rowconfigure(2, weight=1)

        nav = ctk.CTkFrame(self, fg_color="transparent")
        nav.grid(row=0, column=0, columnspan=2, sticky="w", pady=(0, 10))
        ctk.CTkButton(nav, text="‹", width=34, height=32, fg_color=CARD, text_color=TEXT,
                      hover_color=CARD_ALT, command=lambda: self.shift(-1)).pack(side="left")
        self.year_label = ctk.CTkLabel(nav, text="", width=100, font=F("h2"))
        self.year_label.pack(side="left")
        ctk.CTkButton(nav, text="›", width=34, height=32, fg_color=CARD, text_color=TEXT,
                      hover_color=CARD_ALT, command=lambda: self.shift(1)).pack(side="left")

        cards = ctk.CTkFrame(self, fg_color="transparent")
        cards.grid(row=1, column=0, columnspan=2, sticky="we", pady=(0, 12))
        cards.grid_columnconfigure((0, 1, 2), weight=1, uniform="s")
        self.income = StatCard(cards, "Income this year", C_INCOME)
        self.expense = StatCard(cards, "Expense this year", C_EXPENSE)
        self.balance = StatCard(cards, "Saved this year", TEXT)
        self.income.grid(row=0, column=0, sticky="we", padx=(0, 8))
        self.expense.grid(row=0, column=1, sticky="we", padx=8)
        self.balance.grid(row=0, column=2, sticky="we", padx=(8, 0))

        chart_card = Card(self)
        chart_card.grid(row=2, column=0, sticky="nsew", padx=(0, 12))
        ctk.CTkLabel(chart_card, text="Month by month", font=F("h2"), anchor="w").pack(
            fill="x", padx=18, pady=(14, 0))
        self.chart = TrendChart(chart_card)
        self.chart.pack(fill="both", expand=True, padx=12, pady=(4, 12))

        self.table = Card(self, width=430)
        self.table.grid(row=2, column=1, sticky="ns")
        self.table.grid_propagate(False)

    def shift(self, delta):
        self.year += delta
        self.refresh()

    def refresh(self):
        app = self.app
        rows = app.db.year_summary(self.year)
        cur = app.currency
        inc = sum(r[3] for r in rows)
        exp = sum(r[4] for r in rows)
        self.year_label.configure(text=str(self.year))
        self.income.set(format_money(inc, cur))
        self.expense.set(format_money(exp, cur))
        self.balance.set(format_money(inc - exp, cur), C_INCOME if inc >= exp else C_EXPENSE)
        self.chart.set_data(rows)

        for w in self.table.winfo_children():
            w.destroy()
        bg = resolve(CARD)
        grid = tk.Frame(self.table, bg=bg)
        grid.pack(fill="both", expand=True, padx=14, pady=12)
        for c in (1, 2, 3):
            grid.columnconfigure(c, weight=1)

        def cell(r, c, text, color=None, font="body", anchor="e"):
            lbl = tk.Label(grid, text=text, bg=bg, fg=resolve(color or TEXT), font=F(font),
                           anchor=anchor)
            lbl.grid(row=r, column=c, sticky="we", padx=4, pady=3)
            return lbl
        for c, h in enumerate(("Month", "Income", "Expense", "Balance")):
            cell(0, c, h, MUTED, "small_bold", "w" if c == 0 else "e")
        for i, (_, y, m, i_amt, e_amt) in enumerate(rows, start=1):
            net = i_amt - e_amt
            cell(i, 0, calendar.month_abbr[m], anchor="w")
            cell(i, 1, f"{i_amt:,.0f}" if i_amt else "-", C_INCOME if i_amt else MUTED)
            cell(i, 2, f"{e_amt:,.0f}" if e_amt else "-", C_EXPENSE if e_amt else MUTED)
            cell(i, 3, f"{net:,.0f}" if (i_amt or e_amt) else "-",
                 (C_INCOME if net >= 0 else C_EXPENSE) if (i_amt or e_amt) else MUTED, "bold")
            for c in range(4):   # click a month to open it
                for w in grid.grid_slaves(row=i, column=c):
                    w.bind("<Button-1>", lambda e, yy=y, mm=m: self.open_month(yy, mm))
                    w.configure(cursor="hand2")
        tk.Label(grid, text=f"Amounts in {cur}. Click a month to open it.", bg=bg,
                 fg=resolve(MUTED), font=F("small"), anchor="w").grid(
            row=len(rows) + 1, column=0, columnspan=4, sticky="we", pady=(8, 0))

    def open_month(self, year, month):
        self.app.year, self.app.month = year, month
        self.app.show("Transactions")
