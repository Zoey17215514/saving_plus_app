"""Small helper functions used across the app (no GUI code here)."""

import calendar
import math
from datetime import date, datetime, timedelta


def shift_month(year, month, delta):
    """Return (year, month) moved by `delta` months."""
    idx = year * 12 + (month - 1) + delta
    return idx // 12, idx % 12 + 1


def month_key(year, month):
    return f"{year:04d}-{month:02d}"


def month_title(year, month):
    return f"{calendar.month_name[month]} {year}"


def parse_amount(text):
    """Text -> positive float, or None if invalid."""
    try:
        value = float(str(text).replace(",", "").strip())
    except ValueError:
        return None
    if not math.isfinite(value) or value <= 0 or value >= 1e12:
        return None
    return round(value, 2)


def parse_number(text):
    """Text -> float (may be 0 or negative), or None if invalid."""
    try:
        value = float(str(text).replace(",", "").strip())
    except ValueError:
        return None
    if not math.isfinite(value) or abs(value) >= 1e12:
        return None
    return round(value, 2)


def parse_date(text):
    """'2026-12-21' -> '2026-12-21', or None if invalid."""
    try:
        return datetime.strptime(str(text).strip(), "%Y-%m-%d").date().isoformat()
    except ValueError:
        return None


def today_iso():
    return date.today().isoformat()


def add_days(iso, days):
    return date.fromordinal(date.fromisoformat(iso).toordinal() + days).isoformat()


def pretty_date(iso):
    d = date.fromisoformat(iso)
    return f"{calendar.day_abbr[d.weekday()]}, {d.day} {calendar.month_abbr[d.month]}"


def format_money(amount, currency="$", sign=False):
    text = f"{currency} {abs(amount):,.2f}"
    if amount < 0:
        return "-" + text
    if sign and amount > 0:
        return "+" + text
    return text


def abbreviate(value):
    """1234 -> '1.2k', 2500000 -> '2.5M'."""
    value = abs(value)
    if value >= 1_000_000:
        return f"{value / 1_000_000:.1f}M"
    if value >= 1_000:
        return f"{value / 1_000:.1f}k"
    return f"{value:.0f}"


def top_n(rows, n=6):
    """Keep the n biggest (label, value) rows and group the rest as 'Others'."""
    rows = sorted(rows, key=lambda r: r[1], reverse=True)
    if len(rows) <= n:
        return rows
    others = sum(v for _, v in rows[n:])
    return rows[:n] + [("Others", others)]


def next_occurrence(iso, frequency, anchor_day=None):
    """Date of the next repeat after `iso` (Daily / Weekly / Monthly / Yearly).
    `anchor_day` keeps a monthly bill on the same day (e.g. the 31st -> month end)."""
    d = date.fromisoformat(iso)
    if frequency == "Daily":
        return (d + timedelta(days=1)).isoformat()
    if frequency == "Weekly":
        return (d + timedelta(days=7)).isoformat()
    anchor = anchor_day or d.day
    if frequency == "Monthly":
        y, m = shift_month(d.year, d.month, 1)
    elif frequency == "Yearly":
        y, m = d.year + 1, d.month
    else:
        raise ValueError(f"Unknown frequency: {frequency}")
    return date(y, m, min(anchor, calendar.monthrange(y, m)[1])).isoformat()


def valid_pin(text):
    return text.isdigit() and 4 <= len(text) <= 8
