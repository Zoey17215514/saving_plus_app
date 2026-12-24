"""Main window: sidebar, top bar with month switcher, and the pages."""

import logging
import os
import re
import tkinter as tk
import traceback
from datetime import date
from tkinter import messagebox

import customtkinter as ctk

from ..config import (APP_NAME, BG, BORDER, CARD, LOG_FILE, PRIMARY, PRIMARY_HOVER, SIDEBAR,
                      SIDEBAR_HOVER, SIDEBAR_TEXT, TEXT, VERSION, resource_path)
from ..database import Database
from ..utils import month_title, shift_month, today_iso
from . import theme
from .accounts import AccountsPage
from .budget import BudgetPage
from .calendar_view import CalendarPage
from .dashboard import DashboardPage
from .dialogs import TxDialog
from .goals import GoalsPage
from .lock import LockScreen
from .recurring import RecurringPage
from .settings import SettingsPage
from .stats import StatsPage
from .summary import SummaryPage
from .transactions import TransactionsPage

PAGES = [("Dashboard", DashboardPage), ("Transactions", TransactionsPage),
         ("Calendar", CalendarPage), ("Summary", SummaryPage), ("Stats", StatsPage),
         ("Budget", BudgetPage), ("Goals", GoalsPage), ("Recurring", RecurringPage),
         ("Accounts", AccountsPage), ("Settings", SettingsPage)]
MONTH_PAGES = {"Dashboard", "Transactions", "Calendar", "Stats", "Budget"}
ONE_HOUR_MS = 3_600_000


class App(ctk.CTk):
    def __init__(self, db=None):
        super().__init__()
        self.db = db or Database()
        self.title(APP_NAME)
        self.geometry(self.saved_size())
        self.minsize(1000, 660)

        ctk.set_appearance_mode(self.db.get_setting("theme", "Light"))
        ctk.set_default_color_theme("blue")
        theme.init_fonts()
        self.configure(fg_color=BG)
        self.set_icon()

        today = date.today()
        self.year, self.month = today.year, today.month
        self.currency = self.db.get_setting("currency", "$")
        self.current = "Dashboard"
        self.locked = False
        self.pending_toast = None

        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(0, weight=1)
        self.build_sidebar()
        main = ctk.CTkFrame(self, fg_color="transparent")
        main.grid(row=0, column=1, sticky="nsew", padx=20, pady=16)
        main.grid_columnconfigure(0, weight=1)
        main.grid_rowconfigure(1, weight=1)
        self.build_topbar(main)
        self.content = ctk.CTkFrame(main, fg_color="transparent")
        self.content.grid(row=1, column=0, sticky="nsew")
        self.content.grid_columnconfigure(0, weight=1)
        self.content.grid_rowconfigure(0, weight=1)
        self.pages = {name: cls(self.content, self) for name, cls in PAGES}

        self.bind("<Control-n>", lambda e: None if self.locked else self.add_tx())
        self.protocol("WM_DELETE_WINDOW", self.on_close)

        added = self.db.process_recurring(today_iso())
        if added:
            self.pending_toast = f"{added} repeating transaction(s) added"
        self.show("Dashboard")
        if self.db.has_pin():
            self.lock()
        else:
            self.after_unlock()
        self.after(ONE_HOUR_MS, self.hourly_check)

    # ------------------------------------------------------------------ set-up
    def saved_size(self):
        size = self.db.get_setting("window_size", "1120x730")
        return size if re.fullmatch(r"\d{3,4}x\d{3,4}", size) else "1120x730"

    def set_icon(self):
        try:
            self._icon = tk.PhotoImage(file=str(resource_path("assets/icon.png")))
            self.iconphoto(True, self._icon)
            if os.name == "nt":   # CustomTkinter resets the icon, so set it a moment later
                ico = str(resource_path("assets/icon.ico"))
                self.after(300, lambda: self.iconbitmap(ico))
        except (tk.TclError, OSError):
            pass   # a missing icon must never stop the app

    def report_callback_exception(self, exc, val, tb):
        """Show a friendly message (and keep a log) instead of failing silently."""
        try:
            LOG_FILE.parent.mkdir(parents=True, exist_ok=True)
            logging.basicConfig(filename=str(LOG_FILE), level=logging.ERROR)
            logging.error("".join(traceback.format_exception(exc, val, tb)))
        except OSError:
            pass
        messagebox.showerror(APP_NAME, f"Something went wrong:\n{val}\n\nDetails were saved to:\n{LOG_FILE}")

    # ------------------------------------------------------------------ layout
    def build_sidebar(self):
        bar = ctk.CTkFrame(self, width=210, corner_radius=0, fg_color=SIDEBAR)
        bar.grid(row=0, column=0, sticky="ns")
        bar.grid_propagate(False)
        ctk.CTkLabel(bar, text="Saving", font=theme.F("title"), text_color="white",
                     anchor="w").pack(fill="x", padx=22, pady=(22, 0))
        ctk.CTkLabel(bar, text="PLUS", font=theme.F("bold"), text_color="#7fe0b0",
                     anchor="w").pack(fill="x", padx=24, pady=(0, 16))
        self.nav = {}
        for name, _ in PAGES:
            btn = ctk.CTkButton(bar, text=name, anchor="w", height=36, corner_radius=10,
                                fg_color="transparent", hover_color=SIDEBAR_HOVER,
                                text_color=SIDEBAR_TEXT, font=theme.F("bold"),
                                command=lambda n=name: self.show(n))
            btn.pack(fill="x", padx=12, pady=1)
            self.nav[name] = btn
        ctk.CTkLabel(bar, text=f"v{VERSION}", font=theme.F("small"), text_color="#7d93a3").pack(
            side="bottom", pady=12)

    def build_topbar(self, parent):
        top = ctk.CTkFrame(parent, fg_color="transparent")
        top.grid(row=0, column=0, sticky="we", pady=(0, 14))
        top.grid_columnconfigure(0, weight=1)
        self.page_title = ctk.CTkLabel(top, text="", font=theme.F("title"), anchor="w")
        self.page_title.grid(row=0, column=0, sticky="w")

        self.month_bar = ctk.CTkFrame(top, fg_color=CARD, corner_radius=10)
        ctk.CTkButton(self.month_bar, text="‹", width=34, height=32, fg_color="transparent",
                      text_color=TEXT, hover_color=BORDER,
                      command=lambda: self.shift_month(-1)).pack(side="left", padx=(4, 0), pady=3)
        self.month_label = ctk.CTkLabel(self.month_bar, text="", width=150, font=theme.F("bold"))
        self.month_label.pack(side="left")
        ctk.CTkButton(self.month_bar, text="›", width=34, height=32, fg_color="transparent",
                      text_color=TEXT, hover_color=BORDER,
                      command=lambda: self.shift_month(1)).pack(side="left", padx=(0, 4), pady=3)
        self.month_bar.grid(row=0, column=1, padx=10)
        self.today_btn = ctk.CTkButton(top, text="Today", width=64, height=32, fg_color=CARD,
                                       text_color=TEXT, hover_color=BORDER,
                                       command=self.go_today)
        self.today_btn.grid(row=0, column=2)
        ctk.CTkButton(top, text="+ Add", width=90, height=36, font=theme.F("bold"),
                      fg_color=PRIMARY, hover_color=PRIMARY_HOVER,
                      command=lambda: self.add_tx()).grid(row=0, column=3, padx=(12, 0))

    # -------------------------------------------------------------- navigation
    def show(self, name):
        self.current = name
        for n, page in self.pages.items():
            if n == name:
                page.grid(row=0, column=0, sticky="nsew")
            else:
                page.grid_remove()
        for n, btn in self.nav.items():
            btn.configure(fg_color=SIDEBAR_HOVER if n == name else "transparent")
        self.page_title.configure(text=name)
        if name in MONTH_PAGES:
            self.month_bar.grid()
            self.today_btn.grid()
        else:
            self.month_bar.grid_remove()
            self.today_btn.grid_remove()
        self.refresh()

    def shift_month(self, delta):
        self.year, self.month = shift_month(self.year, self.month, delta)
        self.refresh()

    def go_today(self):
        t = date.today()
        self.year, self.month = t.year, t.month
        self.refresh()

    def go_to_date(self, iso):
        """Show the month of `iso` (used after saving a transaction)."""
        self.year, self.month = int(iso[:4]), int(iso[5:7])
        self.pages["Calendar"].selected = iso
        self.refresh()

    # ----------------------------------------------------------------- actions
    def add_tx(self, default_date=None):
        TxDialog(self, default_date=default_date)

    def edit_tx(self, tid):
        tx = self.db.get_tx(tid)
        if tx:
            TxDialog(self, tx)

    def set_currency(self, symbol):
        symbol = symbol.strip()
        if symbol:
            self.currency = symbol
            self.db.set_setting("currency", symbol)
            self.refresh()

    def set_theme(self, mode):
        self.db.set_setting("theme", mode)
        ctk.set_appearance_mode(mode)
        self.after(60, self.refresh)

    def reload_settings(self):
        """Re-read currency/theme after a backup was restored."""
        self.currency = self.db.get_setting("currency", "$")
        ctk.set_appearance_mode(self.db.get_setting("theme", "Light"))
        self.after(60, self.refresh)

    def refresh(self):
        self.month_label.configure(text=month_title(self.year, self.month))
        # only the visible page is redrawn; the others redraw when opened
        self.pages[self.current].refresh()

    # ---------------------------------------------------------- lock and timers
    def lock(self):
        self.locked = True
        LockScreen(self, on_unlock=self.after_unlock)

    def after_unlock(self):
        self.locked = False
        if self.pending_toast:
            self.toast(self.pending_toast)
            self.pending_toast = None

    def toast(self, text, ms=5000):
        label = ctk.CTkLabel(self, text=f"  {text}  ", fg_color=PRIMARY, text_color="white",
                             corner_radius=8, height=34, font=theme.F("bold"))
        label.place(relx=0.985, rely=0.975, anchor="se")
        label.after(ms, label.destroy)

    def hourly_check(self):
        """Keeps repeats up to date if the app stays open for days."""
        added = self.db.process_recurring(today_iso())
        if added:
            self.refresh()
            self.toast(f"{added} repeating transaction(s) added")
        self.after(ONE_HOUR_MS, self.hourly_check)

    def on_close(self):
        try:
            self.db.set_setting("window_size", f"{self.winfo_width()}x{self.winfo_height()}")
        finally:
            self.db.close()
            self.destroy()
