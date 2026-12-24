"""Transactions page: month list grouped by day, with search and type filter."""

import tkinter as tk

import customtkinter as ctk

from ..config import C_EXPENSE, C_INCOME, CARD, CARD_ALT, MUTED, TEXT
from ..utils import format_money, month_key, pretty_date
from .theme import F, resolve
from .widgets import Card, Page, TxRow, empty_label


class TransactionsPage(Page):
    def __init__(self, master, app):
        super().__init__(master, app)
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(1, weight=1)
        self._after = None

        bar = ctk.CTkFrame(self, fg_color="transparent")
        bar.grid(row=0, column=0, sticky="we", pady=(0, 10))
        self.search = ctk.CTkEntry(bar, width=280, height=34,
                                   placeholder_text="Search category, note or account")
        self.search.pack(side="left")
        self.search.bind("<KeyRelease>", self.on_search)
        self.all_time = ctk.CTkSwitch(bar, text="All time", command=self.refresh)
        self.all_time.pack(side="left", padx=16)
        self.filter = ctk.CTkSegmentedButton(
            bar, values=["All", "Expense", "Income", "Transfer"],
            command=lambda v: self.refresh(), height=32)
        self.filter.set("All")
        self.filter.pack(side="right")

        card = Card(self)
        card.grid(row=1, column=0, sticky="nsew")
        self.list = ctk.CTkScrollableFrame(card, fg_color="transparent")
        self.list.pack(fill="both", expand=True, padx=4, pady=4)
        self.list.grid_columnconfigure(0, weight=1)

    def on_search(self, *_):
        if self._after:
            self.after_cancel(self._after)
        self._after = self.after(250, self.refresh)

    def refresh(self):
        app = self.app
        for w in self.list.winfo_children():
            w.destroy()
        kind = self.filter.get()
        everything = bool(self.all_time.get())
        rows = app.db.month_tx(None if everything else month_key(app.year, app.month),
                               self.search.get().strip(),
                               None if kind == "All" else kind,
                               limit=500 if everything else None)
        if not rows:
            empty_label(self.list, "Nothing here yet. Click “+ Add” to record a transaction."
                        ).grid(row=0, column=0, pady=40)
            return
        # group by day
        days = {}
        for tx in rows:
            days.setdefault(tx["date"], []).append(tx)
        r = 0
        for day, items in days.items():
            inc = sum(t["amount"] for t in items if t["type"] == "Income")
            exp = sum(t["amount"] for t in items if t["type"] == "Expense")
            head = tk.Frame(self.list, bg=resolve(CARD_ALT))
            head.grid(row=r, column=0, sticky="we", pady=(8, 0))
            head.columnconfigure(0, weight=1)
            tk.Label(head, text=pretty_date(day), bg=resolve(CARD_ALT), fg=resolve(TEXT),
                     font=F("bold"), anchor="w").grid(row=0, column=0, sticky="we", padx=14, pady=5)
            if exp:
                tk.Label(head, text=f"-{format_money(exp, app.currency)}", bg=resolve(CARD_ALT),
                         fg=resolve(C_EXPENSE), font=F("small_bold")).grid(row=0, column=2, padx=8)
            if inc:
                tk.Label(head, text=f"+{format_money(inc, app.currency)}", bg=resolve(CARD_ALT),
                         fg=resolve(C_INCOME), font=F("small_bold")).grid(row=0, column=1, padx=8)
            r += 1
            for tx in items:
                TxRow(self.list, tx, app.currency, on_click=app.edit_tx).grid(
                    row=r, column=0, sticky="we")
                r += 1
