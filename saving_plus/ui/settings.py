"""Settings page: theme, currency, categories, PIN lock, data tools."""

import tkinter as tk
from tkinter import filedialog, messagebox

import customtkinter as ctk

from ..config import (APP_NAME, BORDER, CARD_ALT, CURRENCIES, C_EXPENSE, EXPENSE, INCOME,
                      MUTED, PRIMARY, PRIMARY_HOVER, TEXT, VERSION)
from .dialogs import PinDialog
from .theme import F
from .widgets import Card, Page


class SettingsPage(Page):
    def __init__(self, master, app):
        super().__init__(master, app)
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(0, weight=1)
        self.scroll = ctk.CTkScrollableFrame(self, fg_color="transparent")
        self.scroll.grid(row=0, column=0, sticky="nsew")
        self.scroll.grid_columnconfigure(0, weight=1)
        self.build()

    def section(self, title):
        card = Card(self.scroll)
        card.pack(fill="x", pady=(0, 12))
        ctk.CTkLabel(card, text=title, font=F("h2"), anchor="w").pack(
            fill="x", padx=18, pady=(14, 6))
        return card

    def button_row(self, parent, items):
        row = ctk.CTkFrame(parent, fg_color="transparent")
        row.pack(fill="x", padx=18, pady=(0, 8))
        for text, cmd in items:
            ctk.CTkButton(row, text=text, width=130, fg_color=CARD_ALT, text_color=TEXT,
                          hover_color=BORDER, command=cmd).pack(side="left", padx=(0, 10))
        return row

    def build(self):
        app = self.app

        card = self.section("Appearance")
        self.theme_seg = ctk.CTkSegmentedButton(card, values=["Light", "Dark", "System"],
                                                command=lambda v: app.set_theme(v))
        self.theme_seg.set(app.db.get_setting("theme", "Light"))
        self.theme_seg.pack(anchor="w", padx=18, pady=(0, 16))

        card = self.section("Currency")
        row = ctk.CTkFrame(card, fg_color="transparent")
        row.pack(fill="x", padx=18, pady=(0, 16))
        self.cur_var = tk.StringVar(value=app.currency)
        ctk.CTkComboBox(row, values=CURRENCIES, variable=self.cur_var, width=120,
                        command=lambda v: app.set_currency(v)).pack(side="left")
        ctk.CTkButton(row, text="Apply", width=80, fg_color=PRIMARY, hover_color=PRIMARY_HOVER,
                      command=lambda: app.set_currency(self.cur_var.get())).pack(
            side="left", padx=10)
        ctk.CTkLabel(row, text="Pick one or type your own symbol.", font=F("small"),
                     text_color=MUTED).pack(side="left")

        card = self.section("Security")
        self.pin_status = ctk.CTkLabel(card, text="", font=F("body"), anchor="w")
        self.pin_status.pack(fill="x", padx=18)
        self.pin_row = ctk.CTkFrame(card, fg_color="transparent")
        self.pin_row.pack(fill="x", padx=18, pady=(6, 4))
        ctk.CTkLabel(card, text="The PIN keeps other people out of the app. It does not encrypt "
                                "the data file.", font=F("small"), text_color=MUTED,
                     anchor="w").pack(fill="x", padx=18, pady=(0, 14))

        card = self.section("Categories")
        self.cat_area = ctk.CTkFrame(card, fg_color="transparent")
        self.cat_area.pack(fill="x", padx=18, pady=(0, 16))
        self.cat_area.grid_columnconfigure((0, 1), weight=1, uniform="c")
        self.cat_vars = {}

        card = self.section("Your data")
        self.button_row(card, [("Export CSV", self.export_csv), ("Import CSV", self.import_csv),
                               ("Back up database", self.backup),
                               ("Restore backup", self.restore)])
        self.button_row(card, [("Load sample data", self.sample)])
        ctk.CTkButton(card, text="Delete all transactions", width=180, fg_color=C_EXPENSE,
                      hover_color="#b53833", command=self.reset).pack(
            anchor="w", padx=18, pady=(4, 8))
        ctk.CTkLabel(card, text=f"Stored on this computer in:\n{app.db.path}", font=F("small"),
                     text_color=MUTED, anchor="w", justify="left").pack(
            fill="x", padx=18, pady=(0, 14))

        ctk.CTkLabel(self.scroll, text=f"{APP_NAME} v{VERSION}", font=F("small"),
                     text_color=MUTED).pack(pady=6)

    def refresh(self):
        app = self.app
        self.cur_var.set(app.currency)
        self.theme_seg.set(app.db.get_setting("theme", "Light"))
        self.build_pin()
        self.build_categories()

    # ------------------------------------------------------------------- PIN
    def build_pin(self):
        app = self.app
        for w in self.pin_row.winfo_children():
            w.destroy()
        if app.db.has_pin():
            self.pin_status.configure(text="PIN lock is ON. The app asks for it every time it opens.")
            self.button_row_into(self.pin_row, [
                ("Lock now", app.lock),
                ("Change PIN", lambda: PinDialog(app, "change", self.refresh)),
                ("Remove PIN", lambda: PinDialog(app, "remove", self.refresh))])
        else:
            self.pin_status.configure(text="PIN lock is OFF.")
            self.button_row_into(self.pin_row, [
                ("Set a PIN", lambda: PinDialog(app, "set", self.refresh))])

    @staticmethod
    def button_row_into(row, items):
        for text, cmd in items:
            ctk.CTkButton(row, text=text, width=120, fg_color=CARD_ALT, text_color=TEXT,
                          hover_color=BORDER, command=cmd).pack(side="left", padx=(0, 10))

    # ------------------------------------------------------------ categories
    def build_categories(self):
        for w in self.cat_area.winfo_children():
            w.destroy()
        for col, ttype in enumerate((EXPENSE, INCOME)):
            box = ctk.CTkFrame(self.cat_area, fg_color="transparent")
            box.grid(row=0, column=col, sticky="nwe", padx=(0 if col == 0 else 10, 0))
            ctk.CTkLabel(box, text=ttype, font=F("bold"), text_color=MUTED, anchor="w").pack(
                fill="x", pady=(0, 4))
            for name in self.app.db.category_names(ttype):
                line = ctk.CTkFrame(box, fg_color=CARD_ALT, corner_radius=8)
                line.pack(fill="x", pady=2)
                ctk.CTkLabel(line, text=name, font=F("body"), anchor="w").pack(
                    side="left", padx=10, pady=3)
                ctk.CTkButton(line, text="×", width=26, height=22, fg_color="transparent",
                              text_color=MUTED, hover_color=BORDER,
                              command=lambda n=name, t=ttype: self.remove_cat(n, t)).pack(
                    side="right", padx=4)
            add = ctk.CTkFrame(box, fg_color="transparent")
            add.pack(fill="x", pady=(8, 0))
            entry = ctk.CTkEntry(add, placeholder_text="New category", height=30)
            self.cat_vars[ttype] = entry
            entry.pack(side="left", fill="x", expand=True)
            entry.bind("<Return>", lambda e, t=ttype: self.add_cat(t))
            ctk.CTkButton(add, text="Add", width=50, height=30, fg_color=PRIMARY,
                          hover_color=PRIMARY_HOVER,
                          command=lambda t=ttype: self.add_cat(t)).pack(side="left", padx=(6, 0))

    def add_cat(self, ttype):
        name = self.cat_vars[ttype].get().strip()
        if name and self.app.db.add_category(name, ttype):
            self.app.refresh()

    def remove_cat(self, name, ttype):
        if messagebox.askyesno("Remove category",
                               f"Remove '{name}'? Old transactions keep their category name."):
            self.app.db.delete_category(name, ttype)
            self.app.refresh()

    # ------------------------------------------------------------- data tools
    def export_csv(self):
        path = filedialog.asksaveasfilename(defaultextension=".csv",
                                            initialfile="saving_plus_export.csv",
                                            filetypes=[("CSV file", "*.csv")])
        if path:
            self.app.db.export_csv(path)
            messagebox.showinfo(APP_NAME, f"Exported to:\n{path}\n\nOpens in Excel.")

    def import_csv(self):
        path = filedialog.askopenfilename(filetypes=[("CSV file", "*.csv"), ("All files", "*.*")],
                                          title="Choose a CSV (same format as Export CSV)")
        if not path:
            return
        try:
            done, skipped = self.app.db.import_csv(path)
        except (ValueError, OSError) as exc:
            messagebox.showerror(APP_NAME, str(exc))
            return
        messagebox.showinfo(APP_NAME, f"Imported {done} transaction(s)."
                                      + (f"\nSkipped {skipped} row(s) that were not valid."
                                         if skipped else ""))
        self.app.refresh()

    def backup(self):
        path = filedialog.asksaveasfilename(defaultextension=".db",
                                            initialfile="saving_plus_backup.db",
                                            filetypes=[("Database", "*.db")])
        if path:
            self.app.db.backup(path)
            messagebox.showinfo(APP_NAME, f"Backup saved to:\n{path}")

    def restore(self):
        path = filedialog.askopenfilename(filetypes=[("Database", "*.db"), ("All files", "*.*")],
                                          title="Choose a Saving Plus backup")
        if not path:
            return
        if not messagebox.askyesno(APP_NAME, "Restoring replaces ALL your current data with the "
                                             "backup.\nContinue?", icon="warning"):
            return
        try:
            self.app.db.restore(path)
        except ValueError as exc:
            messagebox.showerror(APP_NAME, str(exc))
            return
        self.app.reload_settings()
        messagebox.showinfo(APP_NAME, "Backup restored.")

    def sample(self):
        if messagebox.askyesno(APP_NAME, "Add 6 months of demo data (transactions, a repeat and "
                                         "two goals)?\nYou can remove the transactions with "
                                         "“Delete all transactions”."):
            self.app.db.load_sample_data()
            self.app.refresh()

    def reset(self):
        if messagebox.askyesno(APP_NAME, "Delete ALL transactions, repeats and budgets?\n"
                                         "This cannot be undone.", icon="warning"):
            self.app.db.reset()
            self.app.refresh()
