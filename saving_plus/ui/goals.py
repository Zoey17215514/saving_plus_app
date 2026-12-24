"""Goals page: save up for something and watch the progress bar fill."""

import math
from datetime import date
from tkinter import messagebox

import customtkinter as ctk

from ..config import (BORDER, CARD_ALT, C_EXPENSE, C_INCOME, C_WARN, MUTED, PRIMARY,
                      PRIMARY_HOVER, TEXT)
from ..utils import format_money
from .dialogs import AmountDialog, GoalDialog
from .theme import F
from .widgets import Card, Page, empty_label


class GoalsPage(Page):
    def __init__(self, master, app):
        super().__init__(master, app)
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(1, weight=1)

        top = ctk.CTkFrame(self, fg_color="transparent")
        top.grid(row=0, column=0, sticky="we", pady=(0, 10))
        ctk.CTkLabel(top, text="Set a target, add money when you can, and watch it grow.",
                     font=F("body"), text_color=MUTED).pack(side="left")
        ctk.CTkButton(top, text="+ New goal", fg_color=PRIMARY, hover_color=PRIMARY_HOVER,
                      command=self.new_goal).pack(side="right")

        self.area = ctk.CTkScrollableFrame(self, fg_color="transparent")
        self.area.grid(row=1, column=0, sticky="nsew")
        self.area.grid_columnconfigure((0, 1), weight=1, uniform="g")

    def refresh(self):
        app = self.app
        for w in self.area.winfo_children():
            w.destroy()
        goals = app.db.goals()
        if not goals:
            empty_label(self.area, "No goals yet. Press “+ New goal” to start saving for something."
                        ).grid(row=0, column=0, columnspan=2, pady=60)
            return
        for i, g in enumerate(goals):
            self.make_card(i, g)

    def make_card(self, i, g):
        app, cur = self.app, self.app.currency
        card = Card(self.area)
        card.grid(row=i // 2, column=i % 2, sticky="we", padx=6, pady=6)
        ratio = min(g["saved"] / g["target"], 1) if g["target"] else 0
        done = g["saved"] >= g["target"]
        ctk.CTkLabel(card, text=g["name"], font=F("h2"), anchor="w").pack(
            fill="x", padx=18, pady=(14, 0))
        ctk.CTkLabel(card, text=f"{format_money(g['saved'], cur)} of {format_money(g['target'], cur)}",
                     font=F("body"), text_color=C_INCOME if done else TEXT, anchor="w").pack(
            fill="x", padx=18)
        bar = ctk.CTkProgressBar(card, height=12, progress_color=C_INCOME if done else PRIMARY)
        bar.set(ratio)
        bar.pack(fill="x", padx=18, pady=(8, 4))

        if done:
            info, color = "Goal reached!", C_INCOME
        else:
            info, color = f"{ratio:.0%} saved · {format_money(g['target'] - g['saved'], cur)} to go", MUTED
            if g["deadline"]:
                days = (date.fromisoformat(g["deadline"]) - date.today()).days
                if days < 0:
                    info, color = info + f" · deadline passed ({g['deadline']})", C_EXPENSE
                else:
                    months = max(1, math.ceil(days / 30))
                    need = (g["target"] - g["saved"]) / months
                    info += f"\n{days} days left · save about {format_money(need, cur)} / month"
                    color = C_WARN if days < 30 else MUTED
        ctk.CTkLabel(card, text=info, font=F("small"), text_color=color, anchor="w",
                     justify="left").pack(fill="x", padx=18)

        row = ctk.CTkFrame(card, fg_color="transparent")
        row.pack(fill="x", padx=14, pady=(10, 12))
        ctk.CTkButton(row, text="+ Add money", width=96, height=28, fg_color=PRIMARY,
                      hover_color=PRIMARY_HOVER,
                      command=lambda: self.adjust(g, +1)).pack(side="left", padx=4)
        for text, cmd in (("Withdraw", lambda: self.adjust(g, -1)),
                          ("Edit", lambda: self.edit_goal(g)),
                          ("Delete", lambda: self.delete_goal(g))):
            ctk.CTkButton(row, text=text, width=64, height=28, fg_color=CARD_ALT, text_color=TEXT,
                          hover_color=BORDER, command=cmd).pack(side="left", padx=2)

    # ----------------------------------------------------------------- actions
    def new_goal(self):
        def done(name, target, saved, deadline):
            self.app.db.add_goal(name, target, saved, deadline)
            self.app.refresh()
        GoalDialog(self.app, done)

    def edit_goal(self, g):
        def done(name, target, _saved, deadline):
            self.app.db.update_goal(g["id"], name, target, deadline)
            self.app.refresh()
        GoalDialog(self.app, done, goal=g)

    def adjust(self, g, sign):
        verb = "Add money to" if sign > 0 else "Withdraw from"

        def done(value):
            if value > 0:
                self.app.db.adjust_goal(g["id"], sign * value)
                self.app.refresh()
        AmountDialog(self.app, verb, f"{verb} {g['name']}", 0, done)

    def delete_goal(self, g):
        if messagebox.askyesno("Delete goal", f"Delete the goal '{g['name']}'?"):
            self.app.db.delete_goal(g["id"])
            self.app.refresh()
