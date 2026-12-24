"""SQLite storage for Saving Plus. All data logic lives here (no GUI code)."""

import csv
import hashlib
import hmac
import os
import random
import secrets
import shutil
import sqlite3
from datetime import date, timedelta
from pathlib import Path

from .config import (DEFAULT_ACCOUNTS, DEFAULT_DB, EXPENSE, EXPENSE_CATEGORIES, INCOME,
                     INCOME_CATEGORIES, LEGACY_DB, TRANSFER)
from .utils import (month_key, next_occurrence, parse_amount, parse_date, shift_month,
                    valid_pin)

SCHEMA = """
CREATE TABLE IF NOT EXISTS accounts(
    id INTEGER PRIMARY KEY,
    name TEXT UNIQUE NOT NULL,
    initial REAL NOT NULL DEFAULT 0);
CREATE TABLE IF NOT EXISTS categories(
    id INTEGER PRIMARY KEY,
    name TEXT NOT NULL,
    type TEXT NOT NULL,
    UNIQUE(name, type));
CREATE TABLE IF NOT EXISTS transactions(
    id INTEGER PRIMARY KEY,
    date TEXT NOT NULL,
    type TEXT NOT NULL,
    amount REAL NOT NULL,
    category TEXT NOT NULL,
    account TEXT NOT NULL,
    to_account TEXT,
    note TEXT NOT NULL DEFAULT '');
CREATE INDEX IF NOT EXISTS idx_tx_date ON transactions(date);
CREATE TABLE IF NOT EXISTS budgets(
    category TEXT PRIMARY KEY,
    amount REAL NOT NULL);
CREATE TABLE IF NOT EXISTS settings(
    key TEXT PRIMARY KEY,
    value TEXT);
CREATE TABLE IF NOT EXISTS recurring(
    id INTEGER PRIMARY KEY,
    type TEXT NOT NULL,
    amount REAL NOT NULL,
    category TEXT NOT NULL,
    account TEXT NOT NULL,
    to_account TEXT,
    note TEXT NOT NULL DEFAULT '',
    frequency TEXT NOT NULL,
    start_date TEXT NOT NULL,
    next_date TEXT NOT NULL,
    end_date TEXT,
    active INTEGER NOT NULL DEFAULT 1);
CREATE TABLE IF NOT EXISTS goals(
    id INTEGER PRIMARY KEY,
    name TEXT NOT NULL,
    target REAL NOT NULL,
    saved REAL NOT NULL DEFAULT 0,
    deadline TEXT);
"""


class Database:
    def __init__(self, path=None):
        explicit = path or os.environ.get("SAVING_PLUS_DB")
        path = Path(explicit or DEFAULT_DB)
        path.parent.mkdir(parents=True, exist_ok=True)
        # v1 kept its data inside the project folder: carry it over once.
        if not explicit and not path.exists() and Path(LEGACY_DB).exists():
            shutil.copy(LEGACY_DB, path)
        self.path = str(path)
        self.con = sqlite3.connect(self.path)
        self.con.row_factory = sqlite3.Row
        self.con.executescript(SCHEMA)
        self._seed()

    def close(self):
        self.con.close()

    def _seed(self):
        if self.con.execute("SELECT COUNT(*) FROM accounts").fetchone()[0] == 0:
            for name in DEFAULT_ACCOUNTS:
                self.con.execute("INSERT INTO accounts(name) VALUES(?)", (name,))
        if self.con.execute("SELECT COUNT(*) FROM categories").fetchone()[0] == 0:
            for name in EXPENSE_CATEGORIES:
                self.con.execute("INSERT INTO categories(name,type) VALUES(?,?)",
                                 (name, EXPENSE))
            for name in INCOME_CATEGORIES:
                self.con.execute("INSERT INTO categories(name,type) VALUES(?,?)",
                                 (name, INCOME))
        self.con.commit()

    # ---------------------------------------------------------------- settings
    def get_setting(self, key, default=""):
        row = self.con.execute("SELECT value FROM settings WHERE key=?", (key,)).fetchone()
        return row["value"] if row else default

    def set_setting(self, key, value):
        self.con.execute("INSERT OR REPLACE INTO settings(key,value) VALUES(?,?)",
                         (key, str(value)))
        self.con.commit()

    # --------------------------------------------------------------------- PIN
    @staticmethod
    def _hash_pin(pin, salt):
        return hashlib.pbkdf2_hmac("sha256", pin.encode(), bytes.fromhex(salt), 120_000).hex()

    def has_pin(self):
        return bool(self.get_setting("pin_hash"))

    def set_pin(self, pin):
        if not valid_pin(pin):
            raise ValueError("PIN must be 4 to 8 digits.")
        salt = secrets.token_hex(16)
        self.set_setting("pin_salt", salt)
        self.set_setting("pin_hash", self._hash_pin(pin, salt))

    def check_pin(self, pin):
        stored = self.get_setting("pin_hash")
        if not stored:
            return True
        return hmac.compare_digest(self._hash_pin(pin, self.get_setting("pin_salt")), stored)

    def clear_pin(self):
        self.con.execute("DELETE FROM settings WHERE key IN ('pin_hash','pin_salt')")
        self.con.commit()

    # ---------------------------------------------------------------- accounts
    def account_names(self):
        return [r["name"] for r in self.con.execute("SELECT name FROM accounts ORDER BY id")]

    def account_initial(self, name):
        r = self.con.execute("SELECT initial FROM accounts WHERE name=?", (name,)).fetchone()
        return r["initial"] if r else 0.0

    def add_account(self, name, initial=0.0):
        name = name.strip()
        if not name:
            return False
        cur = self.con.execute("INSERT OR IGNORE INTO accounts(name,initial) VALUES(?,?)",
                               (name, initial))
        self.con.commit()
        return cur.rowcount > 0

    def update_account(self, old, new, initial):
        """Rename an account and/or change its starting balance. Returns error text or None."""
        new = new.strip()
        if not new:
            return "Please enter a name."
        if new != old and new in self.account_names():
            return "That account already exists."
        self.con.execute("UPDATE accounts SET name=?, initial=? WHERE name=?", (new, initial, old))
        if new != old:
            self.con.execute("UPDATE transactions SET account=? WHERE account=?", (new, old))
            self.con.execute("UPDATE transactions SET to_account=? WHERE to_account=?", (new, old))
            self.con.execute("UPDATE recurring SET account=? WHERE account=?", (new, old))
            self.con.execute("UPDATE recurring SET to_account=? WHERE to_account=?", (new, old))
        self.con.commit()
        return None

    def delete_account(self, name):
        """Delete an account. Returns an error message, or None if it worked."""
        if len(self.account_names()) <= 1:
            return "You need at least one account."
        used = self.con.execute(
            "SELECT (SELECT COUNT(*) FROM transactions WHERE account=? OR to_account=?)"
            " + (SELECT COUNT(*) FROM recurring WHERE account=? OR to_account=?)",
            (name, name, name, name)).fetchone()[0]
        if used:
            return f"'{name}' is used by {used} transaction(s) or repeats. Edit or delete them first."
        self.con.execute("DELETE FROM accounts WHERE name=?", (name,))
        self.con.commit()
        return None

    def balances(self):
        """{account: current balance} = starting balance + income - expense +/- transfers."""
        bal = {r["name"]: r["initial"] for r in
               self.con.execute("SELECT name, initial FROM accounts ORDER BY id")}
        for r in self.con.execute(
                "SELECT account, type, SUM(amount) s FROM transactions GROUP BY account, type"):
            if r["account"] not in bal:
                bal[r["account"]] = 0.0
            if r["type"] == INCOME:
                bal[r["account"]] += r["s"]
            else:  # expense and transfer-out both reduce the account
                bal[r["account"]] -= r["s"]
        for r in self.con.execute(
                "SELECT to_account, SUM(amount) s FROM transactions "
                "WHERE type=? AND to_account IS NOT NULL GROUP BY to_account", (TRANSFER,)):
            bal[r["to_account"]] = bal.get(r["to_account"], 0.0) + r["s"]
        return bal

    # -------------------------------------------------------------- categories
    def category_names(self, ttype):
        return [r["name"] for r in self.con.execute(
            "SELECT name FROM categories WHERE type=? ORDER BY id", (ttype,))]

    def add_category(self, name, ttype):
        name = name.strip()
        if not name or ttype == TRANSFER:
            return False
        cur = self.con.execute("INSERT OR IGNORE INTO categories(name,type) VALUES(?,?)",
                               (name, ttype))
        self.con.commit()
        return cur.rowcount > 0

    def delete_category(self, name, ttype):
        self.con.execute("DELETE FROM categories WHERE name=? AND type=?", (name, ttype))
        if ttype == EXPENSE:
            self.con.execute("DELETE FROM budgets WHERE category=?", (name,))
        self.con.commit()

    # ------------------------------------------------------------ transactions
    def add_tx(self, d, ttype, amount, category, account, note="", to_account=None):
        cur = self.con.execute(
            "INSERT INTO transactions(date,type,amount,category,account,to_account,note) "
            "VALUES(?,?,?,?,?,?,?)", (d, ttype, amount, category, account, to_account, note))
        self.con.commit()
        return cur.lastrowid

    def update_tx(self, tid, d, ttype, amount, category, account, note="", to_account=None):
        self.con.execute(
            "UPDATE transactions SET date=?,type=?,amount=?,category=?,account=?,"
            "to_account=?,note=? WHERE id=?",
            (d, ttype, amount, category, account, to_account, note, tid))
        self.con.commit()

    def delete_tx(self, tid):
        self.con.execute("DELETE FROM transactions WHERE id=?", (tid,))
        self.con.commit()

    def get_tx(self, tid):
        return self.con.execute("SELECT * FROM transactions WHERE id=?", (tid,)).fetchone()

    def month_tx(self, mkey, search="", ttype=None, limit=None):
        """Transactions of one month; pass mkey=None to search all time."""
        sql, args = "SELECT * FROM transactions WHERE 1=1", []
        if mkey:
            sql += " AND substr(date,1,7)=?"
            args.append(mkey)
        if ttype:
            sql += " AND type=?"
            args.append(ttype)
        if search:
            sql += " AND (category LIKE ? OR note LIKE ? OR account LIKE ? OR to_account LIKE ?)"
            args += [f"%{search}%"] * 4
        sql += " ORDER BY date DESC, id DESC"
        if limit:
            sql += f" LIMIT {int(limit)}"
        return self.con.execute(sql, args).fetchall()

    def day_tx(self, iso):
        return self.con.execute(
            "SELECT * FROM transactions WHERE date=? ORDER BY id DESC", (iso,)).fetchall()

    def all_tx(self):
        return self.con.execute("SELECT * FROM transactions ORDER BY date, id").fetchall()

    # --------------------------------------------------------------- summaries
    def totals(self, mkey):
        """(income, expense) for a month. Transfers are not counted."""
        inc = exp = 0.0
        for r in self.con.execute(
                "SELECT type, SUM(amount) s FROM transactions "
                "WHERE substr(date,1,7)=? GROUP BY type", (mkey,)):
            if r["type"] == INCOME:
                inc = r["s"] or 0.0
            elif r["type"] == EXPENSE:
                exp = r["s"] or 0.0
        return inc, exp

    def by_category(self, mkey, ttype):
        return [(r["category"], r["s"]) for r in self.con.execute(
            "SELECT category, SUM(amount) s FROM transactions "
            "WHERE substr(date,1,7)=? AND type=? GROUP BY category ORDER BY s DESC",
            (mkey, ttype))]

    def daily_totals(self, mkey):
        """{day_of_month: [income, expense]} for the calendar view."""
        out = {}
        for r in self.con.execute(
                "SELECT date, type, SUM(amount) s FROM transactions "
                "WHERE substr(date,1,7)=? AND type IN (?,?) GROUP BY date, type",
                (mkey, INCOME, EXPENSE)):
            day = int(r["date"][8:10])
            out.setdefault(day, [0.0, 0.0])[0 if r["type"] == INCOME else 1] = r["s"]
        return out

    def trend(self, year, month, n=6):
        """[(month_key, year, month, income, expense)] for the n months ending at (year, month)."""
        months = [shift_month(year, month, -i) for i in range(n - 1, -1, -1)]
        data = {month_key(y, m): [0.0, 0.0] for y, m in months}
        first, last = month_key(*months[0]), month_key(*months[-1])
        for r in self.con.execute(
                "SELECT substr(date,1,7) mk, type, SUM(amount) s FROM transactions "
                "WHERE substr(date,1,7) BETWEEN ? AND ? AND type IN (?,?) GROUP BY mk, type",
                (first, last, INCOME, EXPENSE)):
            data[r["mk"]][0 if r["type"] == INCOME else 1] = r["s"]
        return [(month_key(y, m), y, m, *data[month_key(y, m)]) for y, m in months]

    def year_summary(self, year):
        """12 rows for January..December of `year` (same shape as trend())."""
        return self.trend(year, 12, 12)

    # ----------------------------------------------------------------- budgets
    def budgets(self):
        return {r["category"]: r["amount"] for r in
                self.con.execute("SELECT category, amount FROM budgets")}

    def set_budget(self, category, amount):
        if amount <= 0:
            self.con.execute("DELETE FROM budgets WHERE category=?", (category,))
        else:
            self.con.execute("INSERT OR REPLACE INTO budgets(category,amount) VALUES(?,?)",
                             (category, amount))
        self.con.commit()

    # --------------------------------------------------------------- recurring
    def add_recurring(self, ttype, amount, category, account, note, frequency, start_date,
                      next_date=None, to_account=None, end_date=None):
        cur = self.con.execute(
            "INSERT INTO recurring(type,amount,category,account,to_account,note,frequency,"
            "start_date,next_date,end_date,active) VALUES(?,?,?,?,?,?,?,?,?,?,1)",
            (ttype, amount, category, account, to_account, note, frequency, start_date,
             next_date or start_date, end_date))
        self.con.commit()
        return cur.lastrowid

    def recurring_list(self):
        return self.con.execute("SELECT * FROM recurring ORDER BY active DESC, next_date").fetchall()

    def set_recurring_active(self, rid, active):
        self.con.execute("UPDATE recurring SET active=? WHERE id=?", (1 if active else 0, rid))
        self.con.commit()

    def delete_recurring(self, rid):
        self.con.execute("DELETE FROM recurring WHERE id=?", (rid,))
        self.con.commit()

    def process_recurring(self, today_iso):
        """Post every repeat that is due up to today. Returns how many were added."""
        added = 0
        for r in self.con.execute("SELECT * FROM recurring WHERE active=1").fetchall():
            nxt, anchor, guard = r["next_date"], int(r["start_date"][8:10]), 0
            active = 1
            while nxt <= today_iso and guard < 800:
                if r["end_date"] and nxt > r["end_date"]:
                    active = 0
                    break
                self.con.execute(
                    "INSERT INTO transactions(date,type,amount,category,account,to_account,note)"
                    " VALUES(?,?,?,?,?,?,?)",
                    (nxt, r["type"], r["amount"], r["category"], r["account"],
                     r["to_account"], r["note"]))
                nxt = next_occurrence(nxt, r["frequency"], anchor)
                added += 1
                guard += 1
            if r["end_date"] and nxt > r["end_date"]:
                active = 0
            self.con.execute("UPDATE recurring SET next_date=?, active=? WHERE id=?",
                             (nxt, active, r["id"]))
        self.con.commit()
        return added

    # ------------------------------------------------------------------- goals
    def goals(self):
        return self.con.execute("SELECT * FROM goals ORDER BY id").fetchall()

    def add_goal(self, name, target, saved=0.0, deadline=None):
        cur = self.con.execute("INSERT INTO goals(name,target,saved,deadline) VALUES(?,?,?,?)",
                               (name.strip(), target, max(saved, 0.0), deadline))
        self.con.commit()
        return cur.lastrowid

    def update_goal(self, gid, name, target, deadline):
        self.con.execute("UPDATE goals SET name=?, target=?, deadline=? WHERE id=?",
                         (name.strip(), target, deadline, gid))
        self.con.commit()

    def adjust_goal(self, gid, delta):
        """Add (or, if negative, withdraw) money. Never goes below zero."""
        self.con.execute("UPDATE goals SET saved=MAX(0, saved+?) WHERE id=?", (delta, gid))
        self.con.commit()

    def delete_goal(self, gid):
        self.con.execute("DELETE FROM goals WHERE id=?", (gid,))
        self.con.commit()

    # ------------------------------------------------------------- data tools
    def export_csv(self, path):
        with open(path, "w", newline="", encoding="utf-8-sig") as fh:
            w = csv.writer(fh)
            w.writerow(["Date", "Type", "Category", "Account", "To account", "Amount", "Note"])
            for r in self.all_tx():
                w.writerow([r["date"], r["type"], r["category"], r["account"],
                            r["to_account"] or "", f"{r['amount']:.2f}", r["note"]])

    def import_csv(self, path):
        """Import a CSV in the same format as export_csv. Returns (imported, skipped)."""
        imported = skipped = 0
        with open(path, newline="", encoding="utf-8-sig") as fh:
            reader = csv.DictReader(fh)
            headers = {(h or "").strip().lower() for h in (reader.fieldnames or [])}
            missing = {"date", "type", "amount", "account"} - headers
            if missing:
                raise ValueError("The CSV needs these columns: Date, Type, Category, Account, "
                                 "To account, Amount, Note.\nMissing: " + ", ".join(sorted(missing)))
            for raw in reader:
                row = {(k or "").strip().lower(): (v or "").strip() for k, v in raw.items()}
                d, amount = parse_date(row.get("date", "")), parse_amount(row.get("amount", ""))
                ttype = row.get("type", "").capitalize()
                account, to_acc = row.get("account", ""), row.get("to account", "") or None
                category = row.get("category", "")
                ok = d and amount and account and ttype in (INCOME, EXPENSE, TRANSFER)
                if ok and ttype == TRANSFER:
                    ok = bool(to_acc) and to_acc != account
                    category = TRANSFER
                elif ok:
                    ok = bool(category)
                    to_acc = None
                if not ok:
                    skipped += 1
                    continue
                self.con.execute("INSERT OR IGNORE INTO accounts(name) VALUES(?)", (account,))
                if to_acc:
                    self.con.execute("INSERT OR IGNORE INTO accounts(name) VALUES(?)", (to_acc,))
                if ttype != TRANSFER:
                    self.con.execute("INSERT OR IGNORE INTO categories(name,type) VALUES(?,?)",
                                     (category, ttype))
                self.con.execute(
                    "INSERT INTO transactions(date,type,amount,category,account,to_account,note)"
                    " VALUES(?,?,?,?,?,?,?)",
                    (d, ttype, amount, category, account, to_acc, row.get("note", "")))
                imported += 1
        self.con.commit()
        return imported, skipped

    def backup(self, path):
        dest = sqlite3.connect(path)
        try:
            self.con.backup(dest)
        finally:
            dest.close()

    def restore(self, path):
        """Replace ALL data with a backup file made by backup(). Raises ValueError if invalid."""
        try:
            src = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
            tables = {r[0] for r in src.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        except sqlite3.Error as exc:
            raise ValueError("That file is not a Saving Plus backup.") from exc
        try:
            if not {"transactions", "accounts"} <= tables:
                raise ValueError("That file is not a Saving Plus backup.")
            src.backup(self.con)
        finally:
            src.close()
        for row in self.con.execute(
                "SELECT type, name FROM sqlite_master WHERE type IN ('trigger','view')").fetchall():
            self.con.execute(f'DROP {row["type"].upper()} IF EXISTS "{row["name"]}"')
        self.con.executescript(SCHEMA)   # older backups may lack newer tables
        self._seed()

    def reset(self):
        """Delete all transactions, repeats and budgets (accounts, categories, goals stay)."""
        for table in ("transactions", "recurring", "budgets"):
            self.con.execute(f"DELETE FROM {table}")
        self.con.commit()

    def load_sample_data(self):
        """Fill the last 6 months with realistic demo data."""
        rnd = random.Random(7)
        today = date.today()
        spend = [("Food", 4, 28, ["Lunch", "Dinner", "Groceries", "Coffee"]),
                 ("Transport", 3, 18, ["Bus", "Fuel", "Ride share"]),
                 ("Shopping", 15, 90, ["Clothes", "Gadget", "Gift"]),
                 ("Bills", 25, 120, ["Phone", "Electric", "Internet"]),
                 ("Entertainment", 8, 40, ["Movie", "Games", "Concert"]),
                 ("Health", 10, 60, ["Pharmacy", "Clinic"]),
                 ("Education", 10, 80, ["Books", "Course"])]
        weights = [8, 6, 3, 3, 3, 1, 1]
        for i in range(5, -1, -1):
            y, m = shift_month(today.year, today.month, -i)
            last = min(28, today.day) if i == 0 else 28
            mk = month_key(y, m)
            self.add_tx(f"{mk}-01", INCOME, 3200 + rnd.randint(-100, 300), "Salary",
                        "Bank", "Monthly pay")
            if last >= 5:
                self.add_tx(f"{mk}-05", INCOME, 150, "Allowance", "Cash", "")
            for _ in range(rnd.randint(14, 20)):
                cat, lo, hi, notes = rnd.choices(spend, weights)[0]
                self.add_tx(f"{mk}-{rnd.randint(1, last):02d}", EXPENSE,
                            round(rnd.uniform(lo, hi), 2), cat,
                            rnd.choice(["Cash", "Card", "Bank"]), rnd.choice(notes))
            self.add_tx(f"{mk}-02", TRANSFER, 300, "Transfer", "Bank", "Top up wallet", "Cash")
        for cat, amt in (("Food", 450), ("Transport", 120), ("Shopping", 200),
                         ("Bills", 350), ("Entertainment", 100)):
            self.set_budget(cat, amt)
        ny, nm = shift_month(today.year, today.month, 1)
        self.add_recurring(EXPENSE, 9.99, "Entertainment", "Card", "Music subscription",
                           "Monthly", f"{month_key(ny, nm)}-03")
        deadline = (today + timedelta(days=240)).isoformat()
        self.add_goal("Japan trip", 3000, 1250, deadline)
        self.add_goal("Emergency fund", 5000, 1800)
