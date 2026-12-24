"""Recurring page: bills and income that repeat (rent, salary, subscriptions)."""

import tkinter as tk
from tkinter import messagebox

import customtkinter as ctk

from ..config import (BORDER, CARD, CARD_ALT, C_EXPENSE, C_INCOME, C_TRANSFER, INCOME, MUTED,
                      PRIMARY, PRIMARY_HOVER, TEXT, TRANSFER)
from ..utils import format_money
from .dialogs import TxDialog
from .theme import F, resolve
from .widgets import Card, Page, empty_label, make_avatar


class RecurringPage(Page):
    def __init__(self, master, app):
        super().__init__(master, app)
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(1, weight=1)

        top = ctk.CTkFrame(self, fg_color="transparent")
        top.grid(row=0, column=0, sticky="we", pady=(0, 10))
        ctk.CTkLabel(top, text="Added automatically when the app starts (and every hour while open).",
                     font=F("body"), text_color=MUTED).pack(side="left")
        ctk.CTkButton(top, text="+ New repeat", fg_color=PRIMARY, hover_color=PRIMARY_HOVER,
                      command=lambda: TxDialog(app, default_repeat="Monthly")).pack(side="right")

        card = Card(self)
        card.grid(row=1, column=0, sticky="nsew")
        self.list = ctk.CTkScrollableFrame(card, fg_color="transparent")
        self.list.pack(fill="both", expand=True, padx=4, pady=4)
        self.list.grid_columnconfigure(0, weight=1)

    def refresh(self):
        app, cur = self.app, self.app.currency
        for w in self.list.winfo_children():
            w.destroy()
        rules = app.db.recurring_list()
        if not rules:
            empty_label(self.list, "Nothing repeats yet. Add a transaction and choose Repeat,\n"
                                   "or press “+ New repeat”.").grid(row=0, column=0, pady=50)
            return
        bg = resolve(CARD)
        for i, r in enumerate(rules):
            row = tk.Frame(self.list, bg=bg)
            row.grid(row=i, column=0, sticky="we")
            row.columnconfigure(1, weight=1)
            make_avatar(row, r["category"], bg=bg).grid(row=0, column=0, rowspan=2,
                                                        padx=(14, 10), pady=8)
            tk.Label(row, text=r["category"], bg=bg, fg=resolve(TEXT), font=F("bold"),
                     anchor="w").grid(row=0, column=1, sticky="we", pady=(8, 0))
            where = (f"{r['account']} → {r['to_account']}" if r["type"] == TRANSFER
                     else r["account"])
            status = (f"Next: {r['next_date']}" if r["active"]
                      else "Paused or finished")
            sub = f"{r['frequency']} · {where} · {status}"
            if r["note"]:
                sub = f"{r['note']} · " + sub
            tk.Label(row, text=sub, bg=bg, fg=resolve(MUTED), font=F("small"),
                     anchor="w").grid(row=1, column=1, sticky="we", pady=(0, 8))
            color, sign = ((C_INCOME, "+") if r["type"] == INCOME
                           else (C_TRANSFER, "") if r["type"] == TRANSFER else (C_EXPENSE, "-"))
            tk.Label(row, text=f"{sign}{format_money(r['amount'], cur)}", bg=bg,
                     fg=resolve(color), font=F("bold"), width=14, anchor="e").grid(
                row=0, column=2, rowspan=2, padx=8)
            btns = ctk.CTkFrame(row, fg_color="transparent")
            btns.grid(row=0, column=3, rowspan=2, padx=(0, 12))
            ctk.CTkButton(btns, text="Pause" if r["active"] else "Resume", width=70, height=28,
                          fg_color=CARD_ALT, text_color=TEXT, hover_color=BORDER,
                          command=lambda rid=r["id"], a=r["active"]: self.toggle(rid, a)).pack(
                side="left", padx=2)
            ctk.CTkButton(btns, text="Delete", width=60, height=28, fg_color=CARD_ALT,
                          text_color=C_EXPENSE, hover_color=BORDER,
                          command=lambda rid=r["id"]: self.delete(rid)).pack(side="left", padx=2)
            tk.Frame(self.list, bg=resolve(BORDER), height=1).grid(row=i, column=0, sticky="sew",
                                                                   padx=14)

    def toggle(self, rid, active):
        self.app.db.set_recurring_active(rid, not active)
        self.app.refresh()

    def delete(self, rid):
        if messagebox.askyesno("Delete repeat",
                               "Stop this repeat? Entries already added stay in your list."):
            self.app.db.delete_recurring(rid)
            self.app.refresh()
