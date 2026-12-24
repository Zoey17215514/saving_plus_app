"""Budget page: monthly limit per expense category with progress bars."""

import customtkinter as ctk

from ..config import (BORDER, CARD_ALT, C_EXPENSE, C_INCOME, EXPENSE, MUTED, TEXT)
from ..utils import format_money, month_key
from .dialogs import AmountDialog
from .theme import F
from .widgets import Card, Page

WARN = ("#d98a0b", "#f2a93b")


class BudgetPage(Page):
    def __init__(self, master, app):
        super().__init__(master, app)
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(1, weight=1)

        self.summary = Card(self)
        self.summary.grid(row=0, column=0, sticky="we", pady=(0, 12))
        self.sum_title = ctk.CTkLabel(self.summary, text="", font=F("h2"), anchor="w")
        self.sum_title.pack(fill="x", padx=18, pady=(14, 4))
        self.sum_bar = ctk.CTkProgressBar(self.summary, height=12)
        self.sum_bar.pack(fill="x", padx=18)
        self.sum_text = ctk.CTkLabel(self.summary, text="", font=F("body"), text_color=MUTED,
                                     anchor="w")
        self.sum_text.pack(fill="x", padx=18, pady=(6, 14))

        card = Card(self)
        card.grid(row=1, column=0, sticky="nsew")
        self.list = ctk.CTkScrollableFrame(card, fg_color="transparent")
        self.list.pack(fill="both", expand=True, padx=8, pady=8)
        self.list.grid_columnconfigure(0, weight=1)

    @staticmethod
    def level_color(ratio):
        return C_EXPENSE if ratio > 1 else WARN if ratio >= 0.8 else C_INCOME

    def refresh(self):
        app = self.app
        cur = app.currency
        spent = dict(app.db.by_category(month_key(app.year, app.month), EXPENSE))
        budgets = app.db.budgets()

        total_budget = sum(budgets.values())
        budget_spent = sum(spent.get(c, 0) for c in budgets)
        if total_budget:
            ratio = budget_spent / total_budget
            color = self.level_color(ratio)
            self.sum_title.configure(text=f"Total budget: {format_money(total_budget, cur)}")
            self.sum_bar.configure(progress_color=color)
            self.sum_bar.set(min(ratio, 1))
            left = total_budget - budget_spent
            msg = (f"{format_money(budget_spent, cur)} spent ({ratio:.0%}). "
                   + (f"{format_money(left, cur)} left this month." if left >= 0
                      else f"Over budget by {format_money(-left, cur)}."))
            self.sum_text.configure(text=msg)
        else:
            self.sum_title.configure(text="No budgets yet")
            self.sum_bar.set(0)
            self.sum_text.configure(text="Pick a category below and press “Set” to add a monthly limit.")

        for w in self.list.winfo_children():
            w.destroy()
        for i, cat in enumerate(app.db.category_names(EXPENSE)):
            row = ctk.CTkFrame(self.list, fg_color="transparent")
            row.grid(row=i, column=0, sticky="we", pady=8, padx=6)
            row.grid_columnconfigure(0, weight=1)
            s, b = spent.get(cat, 0), budgets.get(cat, 0)
            ctk.CTkLabel(row, text=cat, font=F("bold"), anchor="w").grid(row=0, column=0, sticky="w")
            if b:
                ratio = s / b
                ctk.CTkLabel(row, text=f"{format_money(s, cur)} / {format_money(b, cur)}",
                             font=F("body"), text_color=self.level_color(ratio)).grid(
                    row=0, column=1, padx=10)
                bar = ctk.CTkProgressBar(row, height=8, progress_color=self.level_color(ratio))
                bar.set(min(ratio, 1))
            else:
                ctk.CTkLabel(row, text=f"{format_money(s, cur)} spent · no limit",
                             font=F("body"), text_color=MUTED).grid(row=0, column=1, padx=10)
                bar = ctk.CTkProgressBar(row, height=8)
                bar.set(0)
            bar.grid(row=1, column=0, columnspan=2, sticky="we", pady=(4, 0))
            ctk.CTkButton(row, text="Set" if not b else "Edit", width=60, height=28,
                          fg_color=CARD_ALT, text_color=TEXT, hover_color=BORDER,
                          command=lambda c=cat: self.edit(c)).grid(row=0, column=2, rowspan=2,
                                                                  padx=(6, 0))

    def edit(self, category):
        current = self.app.db.budgets().get(category, 0)
        AmountDialog(
            self.app, "Monthly budget", f"Monthly budget for {category}", current,
            lambda v, c=category: (self.app.db.set_budget(c, v), self.app.refresh()),
            hint="Enter 0 to remove the limit.")
