"""All pages and actions of the web app."""

import calendar
import math
import os
import sqlite3
import tempfile
from datetime import date

from flask import (Response, abort, flash, g, redirect, render_template, request, session,
                   url_for)

from ..config import (CHART_COLORS, EXPENSE, INCOME, NO_REPEAT, FREQUENCIES, TRANSFER)
from ..utils import (format_money, month_key, month_title, next_occurrence, parse_amount,
                     parse_date, parse_number, shift_month, today_iso, top_n)
from .charts import donut_svg, trend_svg

MAX_ACCOUNTS, MAX_CATEGORIES, MAX_GOALS = 50, 100, 50


def category_color(name):
    return CHART_COLORS[sum(ord(c) for c in str(name)) % len(CHART_COLORS)]


def register_views(app):
    app.add_template_filter(category_color, "color")

    def db():
        return app.get_db()

    def cur():
        return db().get_setting("currency", "$")

    def fmt(value, sign=False):
        return format_money(value, cur(), sign)

    def month_ctx():
        raw, today = request.args.get("m", ""), date.today()
        try:
            if raw[4] != "-":
                raise ValueError
            y, m = int(raw[:4]), int(raw[5:7])
            if not (1 <= m <= 12 and 2000 <= y <= 2100):
                raise ValueError
        except (ValueError, IndexError):
            y, m = today.year, today.month
        py, pm = shift_month(y, m, -1)
        ny, nm = shift_month(y, m, 1)
        return {"year": y, "month": m, "key": month_key(y, m), "title": month_title(y, m),
                "prev": month_key(py, pm), "next": month_key(ny, nm),
                "is_current": (y, m) == (today.year, today.month)}

    def back(endpoint, **kw):
        return redirect(url_for(endpoint, **kw))

    # ---------------------------------------------------------------- dashboard
    @app.get("/")
    def dashboard():
        d, mc = db(), month_ctx()
        inc, exp = d.totals(mc["key"])
        rows = top_n(d.by_category(mc["key"], EXPENSE), 4)
        total = sum(v for _, v in rows) or 1
        return render_template(
            "dashboard.html", mc=mc, inc=inc, exp=exp,
            trend=trend_svg(d.trend(mc["year"], mc["month"], 6)),
            donut=donut_svg(rows, "Spent", fmt(exp)),
            legend=[(n, v / total, CHART_COLORS[i % 10]) for i, (n, v) in enumerate(rows)],
            recent=d.month_tx(mc["key"], limit=5))

    # ------------------------------------------------------------- transactions
    @app.get("/transactions")
    def transactions():
        d, mc = db(), month_ctx()
        q = request.args.get("q", "").strip()[:60]
        kind = request.args.get("type", "All")
        everything = request.args.get("all") == "1"
        rows = d.month_tx(None if everything else mc["key"], q,
                          kind if kind in (EXPENSE, INCOME, TRANSFER) else None,
                          limit=500 if everything else None)
        groups = {}
        for t in rows:
            groups.setdefault(t["date"], []).append(t)
        days = [(day, items, sum(t["amount"] for t in items if t["type"] == INCOME),
                 sum(t["amount"] for t in items if t["type"] == EXPENSE))
                for day, items in groups.items()]
        return render_template("transactions.html", mc=mc, days=days, q=q, kind=kind,
                               everything=everything, count=len(rows))

    def tx_defaults():
        mc = month_ctx()
        d = request.args.get("d")
        if not (d and parse_date(d)):
            d = today_iso() if mc["is_current"] or "m" not in request.args else f"{mc['key']}-01"
        kind = request.args.get("type")
        return {"date": d, "type": kind if kind in (EXPENSE, INCOME, TRANSFER) else EXPENSE,
                "amount": "", "category": "", "account": "", "to_account": "", "note": "",
                "repeat": request.args.get("repeat", NO_REPEAT)}

    def render_form(tx, errors, tid=None):
        d = db()
        return render_template("tx_form.html", tx=tx, errors=errors, tid=tid,
                               accounts=d.account_names(), cats_expense=d.category_names(EXPENSE),
                               cats_income=d.category_names(INCOME), frequencies=FREQUENCIES,
                               no_repeat=NO_REPEAT), (400 if errors else 200)

    @app.get("/tx/new")
    def tx_new():
        return render_form(tx_defaults(), [])

    @app.get("/tx/<int:tid>")
    def tx_edit(tid):
        row = db().get_tx(tid)
        if not row:
            abort(404)
        tx = dict(row, to_account=row["to_account"] or "", repeat=NO_REPEAT)
        tx["amount"] = f"{row['amount']:.2f}"
        return render_form(tx, [], tid)

    def save_tx(tid=None):
        d, f = db(), request.form
        ttype = f.get("type", EXPENSE)
        tx = {"date": f.get("date", "").strip(), "type": ttype, "amount": f.get("amount", "").strip(),
              "category": f.get("category", "").strip(), "account": f.get("account", ""),
              "to_account": f.get("to_account", ""), "note": f.get("note", "").strip(),
              "repeat": f.get("repeat", NO_REPEAT)}
        errors, accounts = [], d.account_names()
        iso, amount = parse_date(tx["date"]), parse_amount(tx["amount"])
        if ttype not in (EXPENSE, INCOME, TRANSFER):
            errors.append("Choose Expense, Income or Transfer.")
        if not iso:
            errors.append("Date must look like 2026-12-21.")
        if amount is None:
            errors.append("Enter an amount above 0.")
        if tx["account"] not in accounts:
            errors.append("Choose an account.")
        if len(tx["note"]) > 200:
            errors.append("Note is too long (200 characters max).")
        category = tx["category"]
        if ttype == TRANSFER:
            category = TRANSFER
            if tx["to_account"] not in accounts:
                errors.append("Choose the account to send money to.")
            elif tx["to_account"] == tx["account"]:
                errors.append("From and To accounts must be different.")
        else:
            if not category or len(category) > 40:
                errors.append("Enter a category (up to 40 characters).")
            elif category not in d.category_names(ttype) and \
                    len(d.category_names(ttype)) >= MAX_CATEGORIES:
                errors.append("Too many categories. Delete some in Settings.")
        if errors:
            return render_form(tx, errors, tid)
        to_account = tx["to_account"] if ttype == TRANSFER else None
        if ttype != TRANSFER:
            d.add_category(category, ttype)
        if tid:
            if not d.get_tx(tid):
                abort(404)
            d.update_tx(tid, iso, ttype, amount, category, tx["account"], tx["note"], to_account)
        else:
            d.add_tx(iso, ttype, amount, category, tx["account"], tx["note"], to_account)
            if tx["repeat"] in FREQUENCIES:
                d.add_recurring(ttype, amount, category, tx["account"], tx["note"], tx["repeat"],
                                iso, next_occurrence(iso, tx["repeat"], int(iso[8:10])),
                                to_account)
                d.process_recurring(today_iso())
        flash("Saved.")
        return back("transactions", m=iso[:7])

    @app.post("/tx/new")
    def tx_create():
        return save_tx()

    @app.post("/tx/<int:tid>")
    def tx_update(tid):
        return save_tx(tid)

    @app.post("/tx/<int:tid>/delete")
    def tx_delete(tid):
        row = db().get_tx(tid)
        if not row:
            abort(404)
        db().delete_tx(tid)
        flash("Transaction deleted.")
        return back("transactions", m=row["date"][:7])

    # ----------------------------------------------------------------- calendar
    @app.get("/calendar", endpoint="calendar")
    def calendar_view():
        d, mc = db(), month_ctx()
        selected = request.args.get("d", "")
        if not (parse_date(selected) and selected[:7] == mc["key"]):
            selected = today_iso() if today_iso()[:7] == mc["key"] else f"{mc['key']}-01"
        totals = d.daily_totals(mc["key"])
        weeks = []
        for week in calendar.Calendar(0).monthdayscalendar(mc["year"], mc["month"]):
            cells = []
            for day in week:
                if not day:
                    cells.append(None)
                    continue
                iso = f"{mc['key']}-{day:02d}"
                inc, exp = totals.get(day, (0, 0))
                cells.append({"day": day, "iso": iso, "inc": inc, "exp": exp,
                              "today": iso == today_iso(), "selected": iso == selected})
            weeks.append(cells)
        rows = d.day_tx(selected)
        return render_template("calendar.html", mc=mc, weeks=weeks, selected=selected, rows=rows,
                               weekdays=list(calendar.day_abbr),
                               day_inc=sum(t["amount"] for t in rows if t["type"] == INCOME),
                               day_exp=sum(t["amount"] for t in rows if t["type"] == EXPENSE))

    # ------------------------------------------------------------------ summary
    @app.get("/summary")
    def summary():
        try:
            year = int(request.args.get("y", date.today().year))
            if not 2000 <= year <= 2100:
                raise ValueError
        except ValueError:
            year = date.today().year
        rows = db().year_summary(year)
        inc, exp = sum(r[3] for r in rows), sum(r[4] for r in rows)
        return render_template("summary.html", year=year, rows=rows, inc=inc, exp=exp,
                               chart=trend_svg(rows, 250), months=list(calendar.month_abbr))

    # -------------------------------------------------------------------- stats
    @app.get("/stats")
    def stats():
        d, mc = db(), month_ctx()
        kind = request.args.get("t", EXPENSE)
        kind = kind if kind in (EXPENSE, INCOME) else EXPENSE
        rows = d.by_category(mc["key"], kind)
        total = sum(v for _, v in rows)
        shown = top_n(rows, 9)
        items = [(n, v, v / total if total else 0, CHART_COLORS[i % 10])
                 for i, (n, v) in enumerate(shown)]
        return render_template("stats.html", mc=mc, kind=kind, items=items, total=total,
                               donut=donut_svg(shown, f"Total {kind.lower()}", fmt(total), 220, 32))

    # ------------------------------------------------------------------- budget
    @app.get("/budget")
    def budget():
        d, mc = db(), month_ctx()
        spent, budgets = dict(d.by_category(mc["key"], EXPENSE)), d.budgets()
        items = []
        for cat in d.category_names(EXPENSE):
            s, b = spent.get(cat, 0), budgets.get(cat, 0)
            ratio = s / b if b else 0
            items.append({"name": cat, "spent": s, "budget": b, "ratio": ratio,
                          "pct": min(ratio, 1) * 100,
                          "level": "over" if ratio > 1 else "warn" if ratio >= 0.8 else "ok"})
        total_b = sum(budgets.values())
        total_s = sum(spent.get(c, 0) for c in budgets)
        return render_template("budget.html", mc=mc, items=items, total_b=total_b, total_s=total_s,
                               total_pct=min(total_s / total_b, 1) * 100 if total_b else 0)

    @app.post("/budget/set")
    def budget_set():
        cat, amount = request.form.get("category", ""), parse_number(request.form.get("amount") or "0")
        if cat not in db().category_names(EXPENSE) or amount is None or amount < 0:
            flash("Enter a budget of 0 or more.")
        else:
            db().set_budget(cat, amount)
            flash(f"Budget for {cat} saved." if amount else f"Budget for {cat} removed.")
        return back("budget", m=request.form.get("m") or None)

    # -------------------------------------------------------------------- goals
    @app.get("/goals")
    def goals():
        items = []
        for g_ in db().goals():
            ratio = min(g_["saved"] / g_["target"], 1) if g_["target"] else 0
            days = need = None
            if g_["deadline"] and g_["saved"] < g_["target"]:
                days = (date.fromisoformat(g_["deadline"]) - date.today()).days
                if days >= 0:
                    need = (g_["target"] - g_["saved"]) / max(1, math.ceil(days / 30))
            items.append({**dict(g_), "ratio": ratio, "pct": ratio * 100,
                          "done": g_["saved"] >= g_["target"], "days": days, "need": need})
        return render_template("goals.html", items=items)

    def read_goal_form():
        f = request.form
        name, target = f.get("name", "").strip(), parse_amount(f.get("target", ""))
        deadline_text = f.get("deadline", "").strip()
        deadline = parse_date(deadline_text) if deadline_text else None
        if not name or len(name) > 60:
            return None, "Give your goal a name (up to 60 characters)."
        if target is None:
            return None, "Target must be an amount above 0."
        if deadline_text and not deadline:
            return None, "Deadline must look like 2027-06-30."
        return (name, target, deadline), None

    @app.post("/goals/new")
    def goal_new():
        data, error = read_goal_form()
        saved = parse_number(request.form.get("saved") or "0")
        if not error and (saved is None or saved < 0):
            error = "Already saved must be 0 or more."
        if not error and len(db().goals()) >= MAX_GOALS:
            error = "Too many goals."
        if error:
            flash(error)
        else:
            db().add_goal(data[0], data[1], saved, data[2])
            flash("Goal created.")
        return back("goals")

    @app.post("/goals/<int:gid>/edit")
    def goal_edit(gid):
        data, error = read_goal_form()
        if error:
            flash(error)
        else:
            db().update_goal(gid, *data)
            flash("Goal updated.")
        return back("goals")

    @app.post("/goals/<int:gid>/adjust")
    def goal_adjust(gid):
        amount = parse_amount(request.form.get("amount", ""))
        if amount is None:
            flash("Enter an amount above 0.")
        else:
            sign = -1 if request.form.get("action") == "withdraw" else 1
            db().adjust_goal(gid, sign * amount)
        return back("goals")

    @app.post("/goals/<int:gid>/delete")
    def goal_delete(gid):
        db().delete_goal(gid)
        flash("Goal deleted.")
        return back("goals")

    # ---------------------------------------------------------------- recurring
    @app.get("/recurring")
    def recurring():
        return render_template("recurring.html", rules=db().recurring_list())

    @app.post("/recurring/<int:rid>/toggle")
    def recurring_toggle(rid):
        row = next((r for r in db().recurring_list() if r["id"] == rid), None)
        if row:
            db().set_recurring_active(rid, not row["active"])
        return back("recurring")

    @app.post("/recurring/<int:rid>/delete")
    def recurring_delete(rid):
        db().delete_recurring(rid)
        flash("Repeat stopped. Entries already added stay in your list.")
        return back("recurring")

    # ----------------------------------------------------------------- accounts
    @app.get("/accounts")
    def accounts():
        d = db()
        bal = d.balances()
        items = [{"name": n, "balance": b, "initial": d.account_initial(n)} for n, b in bal.items()]
        return render_template("accounts.html", items=items, net=sum(bal.values()))

    @app.post("/accounts/new")
    def account_new():
        name, balance = request.form.get("name", "").strip(), parse_number(
            request.form.get("initial") or "0")
        if not name or len(name) > 40:
            flash("Enter an account name (up to 40 characters).")
        elif balance is None:
            flash("Starting balance must be a number.")
        elif len(db().account_names()) >= MAX_ACCOUNTS:
            flash("Too many accounts.")
        elif not db().add_account(name, balance):
            flash("That account already exists.")
        else:
            flash("Account added.")
        return back("accounts")

    @app.post("/accounts/edit")
    def account_edit():
        old, new = request.form.get("old", ""), request.form.get("name", "").strip()
        balance = parse_number(request.form.get("initial") or "0")
        if old not in db().account_names():
            abort(404)
        if len(new) > 40 or balance is None:
            flash("Check the name and starting balance.")
        else:
            error = db().update_account(old, new, balance)
            flash(error or "Account updated.")
        return back("accounts")

    @app.post("/accounts/delete")
    def account_delete():
        flash(db().delete_account(request.form.get("name", "")) or "Account deleted.")
        return back("accounts")

    # ----------------------------------------------------------------- settings
    @app.get("/settings")
    def settings():
        d = db()
        return render_template("settings.html", cats_expense=d.category_names(EXPENSE),
                               cats_income=d.category_names(INCOME),
                               signup_open=app.config["ALLOW_SIGNUP"])

    @app.post("/settings/currency")
    def set_currency():
        symbol = request.form.get("currency", "").strip()
        if 0 < len(symbol) <= 4:
            db().set_setting("currency", symbol)
            flash("Currency updated.")
        else:
            flash("Currency symbol must be 1 to 4 characters.")
        return back("settings")

    @app.post("/settings/category/add")
    def category_add():
        name, kind = request.form.get("name", "").strip(), request.form.get("type")
        if kind not in (EXPENSE, INCOME) or not name or len(name) > 40:
            flash("Enter a category name (up to 40 characters).")
        elif len(db().category_names(kind)) >= MAX_CATEGORIES:
            flash("Too many categories.")
        else:
            db().add_category(name, kind)
        return back("settings")

    @app.post("/settings/category/delete")
    def category_delete():
        kind = request.form.get("type")
        if kind in (EXPENSE, INCOME):
            db().delete_category(request.form.get("name", ""), kind)
        return back("settings")

    @app.post("/settings/password")
    def change_password():
        if app.config["LOCAL_MODE"]:
            abort(404)
        store = app.extensions["store"]
        old, new = request.form.get("old", ""), request.form.get("new", "")
        if not store.verify_id(g.user["id"], old):
            flash("Current password is wrong.")
        elif new != request.form.get("again", ""):
            flash("The two new passwords don't match.")
        elif (error := store.validate(g.user["username"], new)):
            flash(error)
        else:
            store.set_password(g.user["id"], new)
            flash("Password changed.")
        return back("settings")

    @app.post("/settings/delete-account")
    def delete_account():
        if app.config["LOCAL_MODE"]:
            abort(404)
        store = app.extensions["store"]
        if not store.verify_id(g.user["id"], request.form.get("password", "")):
            flash("Password is wrong, so nothing was deleted.")
            return back("settings")
        open_db = g.pop("db", None)
        if open_db is not None:
            open_db.close()
        store.delete(g.user["id"])
        session.clear()
        flash("Your account and all its data were deleted.")
        return back("login")

    # -------------------------------------------------------------- data tools
    def download(data, name, mime):
        return Response(data, mimetype=mime,
                        headers={"Content-Disposition": f'attachment; filename="{name}"'})

    def temp_path():
        handle, path = tempfile.mkstemp(suffix=".tmp")
        os.close(handle)
        return path

    @app.get("/data/export.csv")
    def export_csv():
        path = temp_path()
        try:
            db().export_csv(path)
            with open(path, "rb") as fh:
                return download(fh.read(), "saving_plus_export.csv", "text/csv")
        finally:
            os.unlink(path)

    @app.get("/data/backup.db")
    def backup_db():
        path = temp_path()
        try:
            db().backup(path)
            with open(path, "rb") as fh:
                return download(fh.read(), "saving_plus_backup.db", "application/octet-stream")
        finally:
            os.unlink(path)

    def uploaded_to_temp():
        file = request.files.get("file")
        if not file or not file.filename:
            flash("Choose a file first.")
            return None
        path = temp_path()
        file.save(path)
        return path

    @app.post("/data/import")
    def import_csv():
        path = uploaded_to_temp()
        if path:
            try:
                done, skipped = db().import_csv(path)
                flash(f"Imported {done} transaction(s)." +
                      (f" Skipped {skipped} invalid row(s)." if skipped else ""))
            except (ValueError, UnicodeDecodeError, OSError) as exc:
                flash(str(exc) if isinstance(exc, ValueError) else "That is not a valid CSV file.")
            finally:
                os.unlink(path)
        return back("settings")

    @app.post("/data/restore")
    def restore_backup():
        path = uploaded_to_temp()
        if path:
            try:
                db().restore(path)
                flash("Backup restored.")
            except (ValueError, sqlite3.Error) as exc:
                flash(str(exc) if isinstance(exc, ValueError) else "That is not a valid backup.")
            finally:
                os.unlink(path)
        return back("settings")

    @app.post("/data/sample")
    def sample_data():
        db().load_sample_data()
        flash("Demo data added.")
        return back("dashboard")

    @app.post("/data/reset")
    def reset_data():
        db().reset()
        flash("All transactions, repeats and budgets were deleted.")
        return back("settings")
