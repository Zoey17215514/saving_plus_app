"""User accounts for the web version: sign-up, password check, login throttling."""

import re
import sqlite3
import time
from pathlib import Path

from werkzeug.security import check_password_hash, generate_password_hash

USERNAME_RE = re.compile(r"^[A-Za-z0-9_.-]{3,30}$")
MIN_PASSWORD = 8
# A throw-away hash so a wrong username takes as long to reject as a wrong password.
_DUMMY_HASH = generate_password_hash("not-a-real-password")


class Throttle:
    """Allow only `limit` events per `window` seconds for each key (kept in memory)."""

    def __init__(self, limit, window):
        self.limit, self.window, self.events = limit, window, {}

    def _recent(self, key):
        now = time.time()
        recent = [t for t in self.events.get(key, []) if now - t < self.window]
        self.events[key] = recent
        return recent

    def blocked(self, key):
        return len(self._recent(key)) >= self.limit

    def hit(self, key):
        self._recent(key).append(time.time())

    def clear(self, key):
        self.events.pop(key, None)

    def wait_minutes(self, key):
        recent = self._recent(key)
        if not recent:
            return 0
        return max(1, int((self.window - (time.time() - min(recent))) / 60) + 1)


class UserStore:
    def __init__(self, data_dir):
        self.dir = Path(data_dir)
        (self.dir / "users").mkdir(parents=True, exist_ok=True)
        self.path = self.dir / "users.db"
        with self._connect() as con:
            con.execute("CREATE TABLE IF NOT EXISTS users("
                        "id INTEGER PRIMARY KEY, username TEXT UNIQUE NOT NULL COLLATE NOCASE,"
                        "pw_hash TEXT NOT NULL, created TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP)")

    def _connect(self):
        con = sqlite3.connect(self.path, timeout=10)
        con.row_factory = sqlite3.Row
        return con

    def count(self):
        with self._connect() as con:
            return con.execute("SELECT COUNT(*) FROM users").fetchone()[0]

    def get(self, uid):
        with self._connect() as con:
            return con.execute("SELECT id, username FROM users WHERE id=?", (uid,)).fetchone()

    def user_db_path(self, uid):
        return self.dir / "users" / f"{int(uid)}.db"

    @staticmethod
    def validate(username, password):
        """Return an error message, or None if both are acceptable."""
        if not USERNAME_RE.match(username):
            return "Username must be 3-30 characters: letters, numbers, dot, dash or underscore."
        if len(password) < MIN_PASSWORD:
            return f"Password must be at least {MIN_PASSWORD} characters."
        if len(password) > 200:
            return "Password is too long."
        if password.lower() == username.lower():
            return "Password must be different from the username."
        return None

    def create(self, username, password):
        """Create a user. Returns (user_id, error)."""
        error = self.validate(username, password)
        if error:
            return None, error
        try:
            with self._connect() as con:
                cur = con.execute("INSERT INTO users(username, pw_hash) VALUES(?,?)",
                                  (username, generate_password_hash(password)))
                return cur.lastrowid, None
        except sqlite3.IntegrityError:
            return None, "That username is already taken."

    def verify(self, username, password):
        """Return the user id if the login is right, otherwise None."""
        with self._connect() as con:
            row = con.execute("SELECT id, pw_hash FROM users WHERE username=?",
                              (username,)).fetchone()
        ok = check_password_hash(row["pw_hash"] if row else _DUMMY_HASH, password)
        return row["id"] if (row and ok) else None

    def verify_id(self, uid, password):
        with self._connect() as con:
            row = con.execute("SELECT pw_hash FROM users WHERE id=?", (uid,)).fetchone()
        return bool(row) and check_password_hash(row["pw_hash"], password)

    def set_password(self, uid, password):
        with self._connect() as con:
            con.execute("UPDATE users SET pw_hash=? WHERE id=?",
                        (generate_password_hash(password), uid))

    def delete(self, uid):
        with self._connect() as con:
            con.execute("DELETE FROM users WHERE id=?", (uid,))
        for suffix in ("", "-wal", "-shm", "-journal"):
            try:
                Path(str(self.user_db_path(uid)) + suffix).unlink()
            except FileNotFoundError:
                pass
