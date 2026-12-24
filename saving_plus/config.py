"""App-wide constants: names, default data and colours."""

import os
import sys
from pathlib import Path

APP_NAME = "Saving Plus"
VERSION = "2.1.0"

# --- where things live -------------------------------------------------------
if getattr(sys, "frozen", False):               # running as a packaged .exe / app
    RESOURCE_ROOT = Path(getattr(sys, "_MEIPASS", Path(sys.executable).parent))
else:                                           # running from source (PyCharm)
    RESOURCE_ROOT = Path(__file__).resolve().parent.parent


def resource_path(relative):
    """Path to a bundled file such as assets/icon.png (works in .exe too)."""
    return RESOURCE_ROOT / relative


def user_data_dir():
    """Per-user folder for the database, so data survives app updates."""
    if os.name == "nt":
        base = Path(os.environ.get("APPDATA") or Path.home() / "AppData" / "Roaming")
    elif sys.platform == "darwin":
        base = Path.home() / "Library" / "Application Support"
    else:
        base = Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local" / "share")
    return base / "SavingPlus"


DATA_DIR = user_data_dir()
DEFAULT_DB = DATA_DIR / "saving_plus.db"
LEGACY_DB = RESOURCE_ROOT / "data" / "saving_plus.db"   # v1 stored data inside the project
LOG_FILE = DATA_DIR / "saving_plus.log"

# --- defaults ----------------------------------------------------------------
EXPENSE_CATEGORIES = ["Food", "Transport", "Shopping", "Bills", "Entertainment",
                      "Health", "Education", "Other"]
INCOME_CATEGORIES = ["Salary", "Allowance", "Bonus", "Other"]
DEFAULT_ACCOUNTS = ["Cash", "Bank", "Card"]

EXPENSE = "Expense"
INCOME = "Income"
TRANSFER = "Transfer"
TX_TYPES = (EXPENSE, INCOME, TRANSFER)

NO_REPEAT = "Does not repeat"
FREQUENCIES = ("Daily", "Weekly", "Monthly", "Yearly")

CURRENCIES = ["$", "RM", "€", "£", "¥", "₩", "₹", "₱", "Rp", "S$", "฿"]

# ---- Colours: every colour is a (light mode, dark mode) pair -----------------
PRIMARY = ("#2f6fed", "#4c86ff")
PRIMARY_HOVER = ("#2559c4", "#3a6fe0")
C_INCOME = ("#1f9d63", "#3ecf8e")
C_EXPENSE = ("#d9453f", "#ff6b66")
C_TRANSFER = ("#3b7dd8", "#6aa3f5")
C_WARN = ("#d98a0b", "#f2a93b")
BG = ("#f3f5f9", "#16181d")
CARD = ("#ffffff", "#22252c")
CARD_ALT = ("#eef1f6", "#2b2f38")
TEXT = ("#1d2430", "#e8ebf0")
MUTED = ("#7a8494", "#9aa3b2")
BORDER = ("#e2e6ee", "#343944")
SIDEBAR = ("#1f3a4d", "#101216")
SIDEBAR_HOVER = ("#2d526b", "#1c2028")
SIDEBAR_TEXT = "#d9e4ec"

CHART_COLORS = ["#4e79a7", "#f28e2b", "#e15759", "#76b7b2", "#59a14f",
                "#edc948", "#b07aa1", "#ff9da7", "#9c755f", "#bab0ac"]
