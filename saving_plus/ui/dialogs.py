"""Pop-up windows: add/edit transaction, ask for an amount, add account."""

import tkinter as tk
from tkinter import messagebox

import customtkinter as ctk

from ..config import (BG, C_EXPENSE, MUTED, PRIMARY, PRIMARY_HOVER, TX_TYPES, EXPENSE,
                      INCOME, TRANSFER, CARD_ALT, TEXT, BORDER, NO_REPEAT, FREQUENCIES)
from ..utils import (add_days, month_key, next_occurrence, parse_amount, parse_date,
                     parse_number, today_iso, valid_pin)
from .theme import F


class Modal(ctk.CTkToplevel):
    """A centred pop-up that blocks the main window until closed."""

    def __init__(self, app, title, width, height):
        super().__init__(app)
        self.app = app
        self.title(title)
        app.update_idletasks()
        x = app.winfo_x() + (app.winfo_width() - width) // 2
        y = app.winfo_y() + (app.winfo_height() - height) // 2
        self.geometry(f"{width}x{height}+{max(x, 0)}+{max(y, 0)}")
        self.resizable(False, False)
        self.configure(fg_color=BG)
        self.transient(app)
        self.bind("<Escape>", lambda e: self.destroy())
        self.after(150, self._grab)

    def _grab(self):
        try:
            self.lift()
            self.grab_set()
            self.focus_force()
        except tk.TclError:
            pass  # window was closed before it appeared

    def error_label(self, parent):
        lbl = ctk.CTkLabel(parent, text="", text_color=C_EXPENSE, font=F("small"), anchor="w")
        return lbl


def _label(parent, text):
    return ctk.CTkLabel(parent, text=text, font=F("body"), text_color=MUTED, anchor="w",
                        width=90)


class TxDialog(Modal):
    """Add a new transaction, or edit/delete an existing one."""

    def __init__(self, app, tx=None, default_date=None, default_repeat=None):
        super().__init__(app, "Edit transaction" if tx else "Add transaction", 460,
                         520 if tx else 580)
        self.db, self.tx = app.db, tx

        if tx:
            start_date = tx["date"]
        elif default_date:
            start_date = default_date
        elif month_key(app.year, app.month) == today_iso()[:7]:
            start_date = today_iso()
        else:
            start_date = f"{month_key(app.year, app.month)}-01"

        self.type_var = tk.StringVar(value=tx["type"] if tx else EXPENSE)
        self.date_var = tk.StringVar(value=start_date)
        self.amount_var = tk.StringVar(value=f"{tx['amount']:.2f}" if tx else "")
        self.cat_var = tk.StringVar(value=tx["category"] if tx and tx["type"] != TRANSFER else "")
        accounts = self.db.account_names()
        self.acc_var = tk.StringVar(value=tx["account"] if tx else accounts[0])
        self.to_var = tk.StringVar(
            value=(tx["to_account"] or "") if tx else (accounts[1] if len(accounts) > 1 else ""))
        self.note_var = tk.StringVar(value=tx["note"] if tx else "")
        self.repeat_var = tk.StringVar(value=default_repeat or NO_REPEAT)

        body = ctk.CTkFrame(self, fg_color="transparent")
        body.pack(fill="both", expand=True, padx=24, pady=(20, 10))
        body.grid_columnconfigure(1, weight=1)

        self.seg = ctk.CTkSegmentedButton(body, values=list(TX_TYPES), command=self.on_type,
                                          font=F("bold"), height=34)
        self.seg.set(self.type_var.get())
        self.seg.grid(row=0, column=0, columnspan=2, sticky="we", pady=(0, 16))

        _label(body, "Date").grid(row=1, column=0, sticky="w", pady=6)
        date_row = ctk.CTkFrame(body, fg_color="transparent")
        date_row.grid(row=1, column=1, sticky="we")
        date_row.grid_columnconfigure(1, weight=1)
        ctk.CTkButton(date_row, text="‹", width=34, fg_color=CARD_ALT, text_color=TEXT,
                      hover_color=BORDER,
                      command=lambda: self.shift_date(-1)).grid(row=0, column=0)
        ctk.CTkEntry(date_row, textvariable=self.date_var, justify="center").grid(
            row=0, column=1, sticky="we", padx=6)
        ctk.CTkButton(date_row, text="›", width=34, fg_color=CARD_ALT, text_color=TEXT,
                      hover_color=BORDER,
                      command=lambda: self.shift_date(1)).grid(row=0, column=2)

        _label(body, "Amount").grid(row=2, column=0, sticky="w", pady=6)
        self.amount_entry = ctk.CTkEntry(body, textvariable=self.amount_var, height=38,
                                         font=F("h2"))
        self.amount_entry.grid(row=2, column=1, sticky="we")

        self.cat_label = _label(body, "Category")
        self.cat_label.grid(row=3, column=0, sticky="w", pady=6)
        self.cat_box = ctk.CTkComboBox(body, variable=self.cat_var, values=[""])
        self.cat_box.grid(row=3, column=1, sticky="we")

        self.acc_label = _label(body, "Account")
        self.acc_label.grid(row=4, column=0, sticky="w", pady=6)
        ctk.CTkComboBox(body, variable=self.acc_var, values=accounts).grid(
            row=4, column=1, sticky="we")

        self.to_label = _label(body, "To account")
        self.to_label.grid(row=5, column=0, sticky="w", pady=6)
        self.to_box = ctk.CTkComboBox(body, variable=self.to_var, values=accounts)
        self.to_box.grid(row=5, column=1, sticky="we")

        _label(body, "Note (optional)").grid(row=6, column=0, sticky="w", pady=6)
        ctk.CTkEntry(body, textvariable=self.note_var).grid(
            row=6, column=1, sticky="we")

        if not tx:   # repeating only makes sense for a new entry
            _label(body, "Repeat").grid(row=7, column=0, sticky="w", pady=6)
            ctk.CTkOptionMenu(body, variable=self.repeat_var, values=[NO_REPEAT, *FREQUENCIES],
                              fg_color=CARD_ALT, button_color=BORDER, text_color=TEXT,
                              button_hover_color=BORDER).grid(row=7, column=1, sticky="we")

        self.error = self.error_label(body)
        self.error.grid(row=8, column=0, columnspan=2, sticky="we", pady=(8, 0))
        tip = "Tip: type a new category or account name to create it."
        if not tx:
            tip += "\nRepeats are added automatically; a past start date is filled in up to today."
        ctk.CTkLabel(body, text=tip, font=F("small"), text_color=MUTED, anchor="w",
                     justify="left").grid(row=9, column=0, columnspan=2, sticky="we")

        btns = ctk.CTkFrame(self, fg_color="transparent")
        btns.pack(fill="x", padx=24, pady=(0, 20))
        if tx:
            ctk.CTkButton(btns, text="Delete", width=90, fg_color=C_EXPENSE,
                          hover_color="#b53833", command=self.delete).pack(side="left")
        ctk.CTkButton(btns, text="Save", width=110, fg_color=PRIMARY,
                      hover_color=PRIMARY_HOVER, command=self.save).pack(side="right")
        ctk.CTkButton(btns, text="Cancel", width=90, fg_color=CARD_ALT, text_color=TEXT,
                      hover_color=BORDER, command=self.destroy).pack(side="right", padx=8)

        self.on_type(self.type_var.get(), keep_category=bool(tx))
        self.bind("<Return>", lambda e: self.save())
        self.after(250, self.amount_entry.focus)

    # -- form behaviour
    def shift_date(self, delta):
        current = parse_date(self.date_var.get()) or today_iso()
        self.date_var.set(add_days(current, delta))

    def on_type(self, ttype, keep_category=False):
        self.type_var.set(ttype)
        self.seg.set(ttype)
        if ttype == TRANSFER:
            self.cat_label.grid_remove()
            self.cat_box.grid_remove()
            self.to_label.grid()
            self.to_box.grid()
            self.acc_label.configure(text="From account")
        else:
            self.to_label.grid_remove()
            self.to_box.grid_remove()
            self.cat_label.grid()
            self.cat_box.grid()
            self.acc_label.configure(text="Account")
            cats = self.db.category_names(ttype)
            self.cat_box.configure(values=cats)
            if not keep_category or not self.cat_var.get():
                self.cat_var.set(cats[0] if cats else "")

    def save(self):
        ttype = self.type_var.get()
        d = parse_date(self.date_var.get())
        if not d:
            return self.fail("Date must look like 2026-12-21.")
        amount = parse_amount(self.amount_var.get())
        if amount is None:
            return self.fail("Enter an amount above 0.")
        account = self.acc_var.get().strip()
        if not account:
            return self.fail("Choose an account.")
        note = self.note_var.get().strip()
        to_account = None
        if ttype == TRANSFER:
            to_account = self.to_var.get().strip()
            if not to_account:
                return self.fail("Choose the account to send money to.")
            if to_account == account:
                return self.fail("From and To accounts must be different.")
            category = TRANSFER
            self.db.add_account(to_account)
        else:
            category = self.cat_var.get().strip()
            if not category:
                return self.fail("Choose a category.")
            self.db.add_category(category, ttype)
        self.db.add_account(account)

        if self.tx:
            self.db.update_tx(self.tx["id"], d, ttype, amount, category, account, note,
                              to_account)
        else:
            self.db.add_tx(d, ttype, amount, category, account, note, to_account)
            repeat = self.repeat_var.get()
            if repeat in FREQUENCIES:
                self.db.add_recurring(ttype, amount, category, account, note, repeat, d,
                                      next_occurrence(d, repeat, int(d[8:10])), to_account)
                self.db.process_recurring(today_iso())
        self.destroy()
        self.app.go_to_date(d)

    def fail(self, message):
        self.error.configure(text=message)

    def delete(self):
        if messagebox.askyesno("Delete", "Delete this transaction?", parent=self):
            self.db.delete_tx(self.tx["id"])
            self.destroy()
            self.app.refresh()


class AmountDialog(Modal):
    """Ask for one number (used for budgets)."""

    def __init__(self, app, title, prompt, initial, on_ok, hint=""):
        super().__init__(app, title, 380, 230)
        self.on_ok = on_ok
        self.var = tk.StringVar(value=f"{initial:.2f}" if initial else "")
        ctk.CTkLabel(self, text=prompt, font=F("h2"), anchor="w").pack(
            fill="x", padx=24, pady=(22, 4))
        if hint:
            ctk.CTkLabel(self, text=hint, font=F("small"), text_color=MUTED, anchor="w").pack(
                fill="x", padx=24)
        self.entry = ctk.CTkEntry(self, textvariable=self.var, height=38, font=F("h2"))
        self.entry.pack(fill="x", padx=24, pady=12)
        self.error = self.error_label(self)
        self.error.pack(fill="x", padx=24)
        row = ctk.CTkFrame(self, fg_color="transparent")
        row.pack(fill="x", padx=24, pady=10)
        ctk.CTkButton(row, text="Save", width=100, fg_color=PRIMARY, hover_color=PRIMARY_HOVER,
                      command=self.ok).pack(side="right")
        ctk.CTkButton(row, text="Cancel", width=90, fg_color=CARD_ALT, text_color=TEXT,
                      hover_color=BORDER, command=self.destroy).pack(side="right", padx=8)
        self.bind("<Return>", lambda e: self.ok())
        self.after(250, self.entry.focus)

    def ok(self):
        value = parse_number(self.var.get() or "0")
        if value is None or value < 0:
            self.error.configure(text="Enter a number (0 or more).")
            return
        self.destroy()
        self.on_ok(value)


class AccountDialog(Modal):
    """Add a new account, or edit one (pass existing=(name, starting_balance))."""

    def __init__(self, app, on_ok, existing=None):
        super().__init__(app, "Edit account" if existing else "Add account", 380, 310)
        self.on_ok, self.existing = on_ok, existing
        self.bal_var = tk.StringVar(value=f"{existing[1]:g}" if existing else "0")
        ctk.CTkLabel(self, text="Edit account" if existing else "New account", font=F("h2"),
                     anchor="w").pack(fill="x", padx=24, pady=(22, 8))
        ctk.CTkLabel(self, text="Name", font=F("body"), text_color=MUTED, anchor="w").pack(
            fill="x", padx=24)
        self.name_entry = ctk.CTkEntry(self, placeholder_text="e.g. Savings, E-wallet")
        if existing:
            self.name_entry.insert(0, existing[0])
        self.name_entry.pack(fill="x", padx=24, pady=(2, 10))
        ctk.CTkLabel(self, text="Starting balance", font=F("body"), text_color=MUTED,
                     anchor="w").pack(fill="x", padx=24)
        ctk.CTkEntry(self, textvariable=self.bal_var).pack(fill="x", padx=24, pady=(2, 6))
        self.error = self.error_label(self)
        self.error.pack(fill="x", padx=24)
        row = ctk.CTkFrame(self, fg_color="transparent")
        row.pack(fill="x", padx=24, pady=10)
        ctk.CTkButton(row, text="Save" if existing else "Add", width=100, fg_color=PRIMARY,
                      hover_color=PRIMARY_HOVER, command=self.ok).pack(side="right")
        ctk.CTkButton(row, text="Cancel", width=90, fg_color=CARD_ALT, text_color=TEXT,
                      hover_color=BORDER, command=self.destroy).pack(side="right", padx=8)
        self.bind("<Return>", lambda e: self.ok())
        self.after(250, self.name_entry.focus)

    def ok(self):
        name = self.name_entry.get().strip()
        balance = parse_number(self.bal_var.get() or "0")
        taken = name in self.app.db.account_names() and (
            not self.existing or name != self.existing[0])
        if not name:
            self.error.configure(text="Please enter a name.")
        elif taken:
            self.error.configure(text="That account already exists.")
        elif balance is None:
            self.error.configure(text="Starting balance must be a number.")
        else:
            self.destroy()
            self.on_ok(name, balance)


class GoalDialog(Modal):
    """Create or edit a savings goal. goal = existing database row, or None."""

    def __init__(self, app, on_ok, goal=None):
        super().__init__(app, "Edit goal" if goal else "New savings goal", 400, 420)
        self.on_ok, self.goal = on_ok, goal
        self.name_var = tk.StringVar(value=goal["name"] if goal else "")
        self.target_var = tk.StringVar(value=f"{goal['target']:g}" if goal else "")
        self.saved_var = tk.StringVar(value="0")
        self.date_var = tk.StringVar(value=(goal["deadline"] or "") if goal else "")
        ctk.CTkLabel(self, text="Edit goal" if goal else "New savings goal", font=F("h2"),
                     anchor="w").pack(fill="x", padx=24, pady=(22, 6))

        def field(label, var, hint=None):
            ctk.CTkLabel(self, text=label, font=F("body"), text_color=MUTED, anchor="w").pack(
                fill="x", padx=24, pady=(6, 0))
            entry = ctk.CTkEntry(self, textvariable=var)
            entry.pack(fill="x", padx=24, pady=(2, 0))
            if hint:
                ctk.CTkLabel(self, text=hint, font=F("small"), text_color=MUTED,
                             anchor="w").pack(fill="x", padx=24)
            return entry
        self.name_entry = field("Goal name (e.g. Laptop, Japan trip)", self.name_var)
        field("Target amount", self.target_var)
        if not goal:
            field("Already saved", self.saved_var)
        field("Deadline (optional)", self.date_var, "Format 2027-06-30. Leave empty for none.")
        self.error = self.error_label(self)
        self.error.pack(fill="x", padx=24, pady=(6, 0))
        row = ctk.CTkFrame(self, fg_color="transparent")
        row.pack(fill="x", padx=24, pady=8)
        ctk.CTkButton(row, text="Save", width=100, fg_color=PRIMARY, hover_color=PRIMARY_HOVER,
                      command=self.ok).pack(side="right")
        ctk.CTkButton(row, text="Cancel", width=90, fg_color=CARD_ALT, text_color=TEXT,
                      hover_color=BORDER, command=self.destroy).pack(side="right", padx=8)
        self.bind("<Return>", lambda e: self.ok())
        self.after(250, self.name_entry.focus)

    def ok(self):
        name = self.name_var.get().strip()
        target = parse_amount(self.target_var.get())
        saved = parse_number(self.saved_var.get() or "0")
        deadline_text = self.date_var.get().strip()
        deadline = parse_date(deadline_text) if deadline_text else None
        if not name:
            self.error.configure(text="Give your goal a name.")
        elif target is None:
            self.error.configure(text="Target must be an amount above 0.")
        elif saved is None or saved < 0:
            self.error.configure(text="Already saved must be 0 or more.")
        elif deadline_text and not deadline:
            self.error.configure(text="Deadline must look like 2027-06-30.")
        else:
            self.destroy()
            self.on_ok(name, target, saved, deadline)


class PinDialog(Modal):
    """mode: 'set' (new PIN), 'change' (current + new) or 'remove' (current)."""

    def __init__(self, app, mode, on_ok):
        height = {"set": 330, "change": 410, "remove": 250}[mode]
        super().__init__(app, "PIN lock", 380, height)
        self.mode, self.on_ok = mode, on_ok
        title = {"set": "Set a PIN", "change": "Change PIN", "remove": "Remove PIN"}[mode]
        ctk.CTkLabel(self, text=title, font=F("h2"), anchor="w").pack(
            fill="x", padx=24, pady=(22, 4))
        self.entries = {}

        def field(key, label):
            ctk.CTkLabel(self, text=label, font=F("body"), text_color=MUTED, anchor="w").pack(
                fill="x", padx=24, pady=(6, 0))
            e = ctk.CTkEntry(self, show="•")
            e.pack(fill="x", padx=24, pady=(2, 0))
            self.entries[key] = e
        if mode in ("change", "remove"):
            field("old", "Current PIN")
        if mode in ("set", "change"):
            field("new", "New PIN (4 to 8 digits)")
            field("again", "Repeat new PIN")
        self.error = self.error_label(self)
        self.error.pack(fill="x", padx=24, pady=(8, 0))
        row = ctk.CTkFrame(self, fg_color="transparent")
        row.pack(fill="x", padx=24, pady=8)
        ctk.CTkButton(row, text="OK", width=90, fg_color=PRIMARY, hover_color=PRIMARY_HOVER,
                      command=self.ok).pack(side="right")
        ctk.CTkButton(row, text="Cancel", width=90, fg_color=CARD_ALT, text_color=TEXT,
                      hover_color=BORDER, command=self.destroy).pack(side="right", padx=8)
        self.bind("<Return>", lambda e: self.ok())
        first = next(iter(self.entries.values()))
        self.after(250, first.focus)

    def ok(self):
        db = self.app.db
        get = lambda k: self.entries[k].get().strip()
        if "old" in self.entries and not db.check_pin(get("old")):
            self.error.configure(text="Current PIN is wrong.")
        elif "new" in self.entries and not valid_pin(get("new")):
            self.error.configure(text="PIN must be 4 to 8 digits.")
        elif "new" in self.entries and get("new") != get("again"):
            self.error.configure(text="The two PINs don't match.")
        else:
            if self.mode == "remove":
                db.clear_pin()
            else:
                db.set_pin(get("new"))
            self.destroy()
            self.on_ok()
