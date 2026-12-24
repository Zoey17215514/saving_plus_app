"""Accounts page: balance of Cash, Bank, Card and any account you add."""

from tkinter import messagebox

import customtkinter as ctk

from ..config import BORDER, CARD_ALT, C_EXPENSE, C_INCOME, MUTED, PRIMARY, PRIMARY_HOVER, TEXT
from ..utils import format_money
from .dialogs import AccountDialog
from .theme import F
from .widgets import Card, Page, StatCard


class AccountsPage(Page):
    def __init__(self, master, app):
        super().__init__(master, app)
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(1, weight=1)

        top = ctk.CTkFrame(self, fg_color="transparent")
        top.grid(row=0, column=0, sticky="we", pady=(0, 12))
        top.grid_columnconfigure(0, weight=1)
        self.total = StatCard(top, "Total balance (all accounts)", TEXT)
        self.total.grid(row=0, column=0, sticky="we")
        ctk.CTkButton(top, text="+ Add account", fg_color=PRIMARY, hover_color=PRIMARY_HOVER,
                      height=36, command=self.add).grid(row=0, column=1, padx=(12, 0), sticky="e")

        self.grid_area = ctk.CTkScrollableFrame(self, fg_color="transparent")
        self.grid_area.grid(row=1, column=0, sticky="nsew")
        self.grid_area.grid_columnconfigure((0, 1), weight=1, uniform="a")

    def refresh(self):
        app = self.app
        balances = app.db.balances()
        net = sum(balances.values())
        self.total.set(format_money(net, app.currency), C_INCOME if net >= 0 else C_EXPENSE)
        for w in self.grid_area.winfo_children():
            w.destroy()
        for i, (name, bal) in enumerate(balances.items()):
            card = Card(self.grid_area)
            card.grid(row=i // 2, column=i % 2, sticky="we", padx=6, pady=6)
            ctk.CTkLabel(card, text=name, font=F("h2"), anchor="w").pack(
                fill="x", padx=18, pady=(14, 0))
            ctk.CTkLabel(card, text=format_money(bal, app.currency), font=F("big"), anchor="w",
                         text_color=C_INCOME if bal >= 0 else C_EXPENSE).pack(
                fill="x", padx=18, pady=(0, 4))
            btns = ctk.CTkFrame(card, fg_color="transparent")
            btns.pack(anchor="e", padx=14, pady=(0, 12))
            ctk.CTkButton(btns, text="Edit", width=60, height=26, fg_color=CARD_ALT,
                          text_color=TEXT, hover_color=BORDER,
                          command=lambda n=name: self.edit(n)).pack(side="left", padx=3)
            ctk.CTkButton(btns, text="Delete", width=60, height=26, fg_color=CARD_ALT,
                          text_color=MUTED, hover_color=BORDER,
                          command=lambda n=name: self.delete(n)).pack(side="left")

    def add(self):
        def done(name, balance):
            self.app.db.add_account(name, balance)
            self.app.refresh()
        AccountDialog(self.app, done)

    def edit(self, name):
        def done(new_name, balance):
            error = self.app.db.update_account(name, new_name, balance)
            if error:
                messagebox.showinfo("Can't save", error)
            self.app.refresh()
        AccountDialog(self.app, done, existing=(name, self.app.db.account_initial(name)))

    def delete(self, name):
        if not messagebox.askyesno("Delete account", f"Delete the account '{name}'?"):
            return
        error = self.app.db.delete_account(name)
        if error:
            messagebox.showinfo("Can't delete", error)
        self.app.refresh()
