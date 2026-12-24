"""Full-window PIN screen shown at start-up (and by 'Lock now')."""

import customtkinter as ctk

from ..config import APP_NAME, BG, C_EXPENSE, MUTED, PRIMARY, PRIMARY_HOVER
from .theme import F
from .widgets import Card


class LockScreen(ctk.CTkFrame):
    def __init__(self, app, on_unlock=None):
        super().__init__(app, fg_color=BG, corner_radius=0)
        self.app, self.on_unlock, self.fails = app, on_unlock, 0
        self.place(x=0, y=0, relwidth=1, relheight=1)
        self.tkraise()

        card = Card(self, width=340, height=330)
        card.place(relx=0.5, rely=0.5, anchor="center")
        card.pack_propagate(False)
        ctk.CTkLabel(card, text=APP_NAME, font=F("title")).pack(pady=(34, 2))
        ctk.CTkLabel(card, text="Enter your PIN to continue", font=F("body"),
                     text_color=MUTED).pack(pady=(0, 18))
        self.entry = ctk.CTkEntry(card, show="•", width=200, height=42, justify="center",
                                  font=F("h2"))
        self.entry.pack()
        self.error = ctk.CTkLabel(card, text="", text_color=C_EXPENSE, font=F("small"))
        self.error.pack(pady=(6, 0))
        self.button = ctk.CTkButton(card, text="Unlock", width=200, height=38,
                                    fg_color=PRIMARY, hover_color=PRIMARY_HOVER,
                                    command=self.try_unlock)
        self.button.pack(pady=(10, 0))
        self.entry.bind("<Return>", lambda e: self.try_unlock())
        self.after(200, self.entry.focus)

    def try_unlock(self):
        if self.app.db.check_pin(self.entry.get().strip()):
            self.destroy()
            if self.on_unlock:
                self.on_unlock()
            return
        self.fails += 1
        self.entry.delete(0, "end")
        self.error.configure(text="Wrong PIN. Try again.")
        if self.fails >= 3:   # slow down guessing
            self.button.configure(state="disabled")
            self.error.configure(text="Too many tries. Wait 5 seconds...")
            self.after(5000, self._enable)

    def _enable(self):
        self.button.configure(state="normal")
        self.error.configure(text="")
        self.entry.focus()
