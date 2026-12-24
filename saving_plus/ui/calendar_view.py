"""Calendar page: income/expense per day, click a day to see or add entries."""

import calendar
import tkinter as tk

import customtkinter as ctk

from ..config import (BG, BORDER, CARD, CARD_ALT, C_EXPENSE, C_INCOME, MUTED, PRIMARY,
                      PRIMARY_HOVER, TEXT)
from ..utils import abbreviate, format_money, month_key, pretty_date, today_iso
from .theme import F, resolve
from .widgets import Card, Page, TxRow, empty_label


class CalendarPage(Page):
    def __init__(self, master, app):
        super().__init__(master, app)
        self.selected = today_iso()
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(0, weight=1)

        left = Card(self)
        left.grid(row=0, column=0, sticky="nsew", padx=(0, 12))
        self.grid_area = ctk.CTkFrame(left, fg_color="transparent")
        self.grid_area.pack(fill="both", expand=True, padx=12, pady=12)

        right = Card(self, width=330)
        right.grid(row=0, column=1, sticky="ns")
        right.pack_propagate(False)
        self.day_title = ctk.CTkLabel(right, text="", font=F("h2"), anchor="w")
        self.day_title.pack(fill="x", padx=18, pady=(16, 0))
        self.day_sum = ctk.CTkLabel(right, text="", font=F("small"), text_color=MUTED, anchor="w")
        self.day_sum.pack(fill="x", padx=18)
        ctk.CTkButton(right, text="+ Add on this day", fg_color=PRIMARY, hover_color=PRIMARY_HOVER,
                      command=lambda: app.add_tx(self.selected)).pack(fill="x", padx=18, pady=12)
        self.day_list = ctk.CTkScrollableFrame(right, fg_color="transparent")
        self.day_list.pack(fill="both", expand=True, padx=2, pady=(0, 6))
        self.day_list.grid_columnconfigure(0, weight=1)

    def refresh(self):
        app = self.app
        mk = month_key(app.year, app.month)
        if self.selected[:7] != mk:
            self.selected = today_iso() if today_iso()[:7] == mk else f"{mk}-01"

        for w in self.grid_area.winfo_children():
            w.destroy()
        for c in range(7):
            self.grid_area.grid_columnconfigure(c, weight=1, uniform="day")
        for c in range(7):
            ctk.CTkLabel(self.grid_area, text=calendar.day_abbr[c], font=F("small_bold"),
                         text_color=MUTED).grid(row=0, column=c, pady=(0, 6))

        totals = app.db.daily_totals(mk)
        weeks = calendar.Calendar(0).monthdayscalendar(app.year, app.month)
        for r, week in enumerate(weeks, start=1):
            self.grid_area.grid_rowconfigure(r, weight=1, uniform="week")
            for c, day in enumerate(week):
                if day:
                    self.make_cell(r, c, day, mk, totals.get(day))

        iso = self.selected
        rows = app.db.day_tx(iso)
        inc = sum(t["amount"] for t in rows if t["type"] == "Income")
        exp = sum(t["amount"] for t in rows if t["type"] == "Expense")
        self.day_title.configure(text=pretty_date(iso))
        self.day_sum.configure(
            text=f"Income {format_money(inc, app.currency)}   Expense {format_money(exp, app.currency)}")
        for w in self.day_list.winfo_children():
            w.destroy()
        if not rows:
            empty_label(self.day_list, "No transactions on this day.").grid(row=0, column=0, pady=30)
        for i, tx in enumerate(rows):
            TxRow(self.day_list, tx, app.currency, on_click=app.edit_tx).grid(
                row=i, column=0, sticky="we")

    def make_cell(self, r, c, day, mk, totals):
        iso = f"{mk}-{day:02d}"
        selected = iso == self.selected
        is_today = iso == today_iso()
        bg = resolve(CARD_ALT)
        cell = tk.Frame(self.grid_area, bg=bg, highlightthickness=2,
                        highlightbackground=resolve(PRIMARY) if selected else bg,
                        highlightcolor=resolve(PRIMARY))
        cell.grid(row=r, column=c, sticky="nsew", padx=2, pady=2)
        tk.Label(cell, text=str(day), bg=bg, anchor="w",
                 fg=resolve(PRIMARY) if is_today else resolve(TEXT),
                 font=F("bold") if is_today else F("body")).pack(fill="x", padx=6, pady=(4, 0))
        if totals:
            if totals[0]:
                tk.Label(cell, text=f"+{abbreviate(totals[0])}", bg=bg, fg=resolve(C_INCOME),
                         font=F("small"), anchor="w").pack(fill="x", padx=6)
            if totals[1]:
                tk.Label(cell, text=f"-{abbreviate(totals[1])}", bg=bg, fg=resolve(C_EXPENSE),
                         font=F("small"), anchor="w").pack(fill="x", padx=6)

        def pick(_=None, d=iso):
            self.selected = d
            self.refresh()
        for w in [cell] + cell.winfo_children():
            w.bind("<Button-1>", pick)
            w.configure(cursor="hand2")
