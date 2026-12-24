"""Small reusable widgets: cards, avatars, transaction rows."""

import tkinter as tk

import customtkinter as ctk

from ..config import (CARD, C_EXPENSE, C_INCOME, C_TRANSFER, EXPENSE, INCOME, MUTED,
                      TEXT, BORDER)
from ..utils import format_money
from .theme import F, category_color, resolve


class Page(ctk.CTkFrame):
    """Base class for every screen."""

    def __init__(self, master, app):
        super().__init__(master, fg_color="transparent")
        self.app = app

    def refresh(self):
        pass


class Card(ctk.CTkFrame):
    def __init__(self, master, **kw):
        kw.setdefault("fg_color", CARD)
        kw.setdefault("corner_radius", 14)
        super().__init__(master, **kw)


class StatCard(Card):
    """Big number with a small title (Income / Expense / Balance)."""

    def __init__(self, master, title, color):
        super().__init__(master)
        ctk.CTkLabel(self, text=title, font=F("body"), text_color=MUTED,
                     anchor="w").pack(fill="x", padx=18, pady=(14, 0))
        self.value = ctk.CTkLabel(self, text="", font=F("big"), text_color=color, anchor="w")
        self.value.pack(fill="x", padx=18, pady=(0, 14))

    def set(self, text, color=None):
        self.value.configure(text=text)
        if color:
            self.value.configure(text_color=color)


def make_avatar(parent, name, size=38, bg=None):
    """Coloured circle with the first letter of `name`."""
    bg = bg or resolve(CARD)
    c = tk.Canvas(parent, width=size, height=size, highlightthickness=0, bg=bg)
    c.create_oval(1, 1, size - 1, size - 1, fill=category_color(name), outline="")
    c.create_text(size / 2, size / 2, text=(name[:1] or "?").upper(), fill="white",
                  font=F("bold"))
    return c


def bind_click(widget, callback):
    """Make a widget and all its children clickable."""
    widget.bind("<Button-1>", lambda e: callback())
    try:
        widget.configure(cursor="hand2")
    except tk.TclError:
        pass
    for child in widget.winfo_children():
        bind_click(child, callback)


class TxRow(tk.Frame):
    """One transaction in a list: avatar | category + note | account | amount."""

    def __init__(self, parent, tx, currency, on_click=None, bg=None):
        bg = bg or resolve(CARD)
        super().__init__(parent, bg=bg)
        ttype = tx["type"]
        title = tx["category"]
        sub = tx["note"] or ""
        if ttype == "Transfer":
            route = f"{tx['account']} → {tx['to_account']}"
            sub = f"{route}  {sub}".strip()
            account = ""
            color, sign = C_TRANSFER, ""
        else:
            account = tx["account"]
            color, sign = (C_INCOME, "+") if ttype == INCOME else (C_EXPENSE, "-")
        amount = f"{sign}{format_money(tx['amount'], currency)}"

        self.columnconfigure(1, weight=1)
        make_avatar(self, title, bg=bg).grid(row=0, column=0, rowspan=2, padx=(14, 10), pady=8)
        tk.Label(self, text=title, bg=bg, fg=resolve(TEXT), font=F("bold"),
                 anchor="w").grid(row=0, column=1, sticky="we", pady=(8, 0))
        tk.Label(self, text=sub, bg=bg, fg=resolve(MUTED), font=F("small"),
                 anchor="w").grid(row=1, column=1, sticky="we", pady=(0, 8))
        tk.Label(self, text=account, bg=bg, fg=resolve(MUTED), font=F("body"),
                 anchor="e").grid(row=0, column=2, rowspan=2, padx=12)
        tk.Label(self, text=amount, bg=bg, fg=resolve(color), font=F("bold"),
                 anchor="e", width=14).grid(row=0, column=3, rowspan=2, padx=(0, 14))
        tk.Frame(self, bg=resolve(BORDER), height=1).grid(row=2, column=0, columnspan=4,
                                                          sticky="we", padx=14)
        if on_click:
            bind_click(self, lambda: on_click(tx["id"]))


def empty_label(parent, text):
    return ctk.CTkLabel(parent, text=text, font=F("body"), text_color=MUTED)


def type_color(ttype):
    return C_INCOME if ttype == INCOME else C_EXPENSE if ttype == EXPENSE else C_TRANSFER
