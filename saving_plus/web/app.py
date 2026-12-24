"""Saving Plus web app: Flask factory, security and sign-in pages."""

import hmac
import os
import secrets
from datetime import timedelta
from pathlib import Path
from urllib.parse import urlparse

from flask import (Flask, abort, flash, g, jsonify, redirect, render_template, request,
                   session, url_for)
from flask.sessions import SecureCookieSessionInterface
from werkzeug.middleware.proxy_fix import ProxyFix

from ..config import APP_NAME, CURRENCIES, VERSION
from ..database import Database
from ..utils import format_money, pretty_date, today_iso
from .auth import Throttle, UserStore

class AutoSecureSessions(SecureCookieSessionInterface):
    """Mark the login cookie 'Secure' whenever the visitor is on https (e.g. via the tunnel),
    and keep it usable on plain http://localhost."""

    def get_cookie_secure(self, app):
        return bool(request.is_secure or app.config.get("SESSION_COOKIE_SECURE"))


PUBLIC_ENDPOINTS = {"login", "register", "healthz", "static", "manifest"}

NAV = [("dashboard", "Dashboard"), ("assistant", "AI Assistant"), ("transactions", "Transactions"), ("calendar", "Calendar"),
       ("summary", "Summary"), ("stats", "Stats"), ("budget", "Budget"), ("goals", "Goals"),
       ("recurring", "Recurring"), ("accounts", "Accounts"), ("settings", "Settings")]


def create_app(data_dir=None, local=None):
    root = Path(__file__).resolve().parents[2]
    data_dir = Path(data_dir or os.environ.get("SAVING_PLUS_WEB_DATA") or root / "web_data")
    data_dir.mkdir(parents=True, exist_ok=True)

    if local is None:
        local = os.environ.get("SAVING_PLUS_LOCAL") == "1"

    app = Flask(__name__)
    if not local:
        # Behind `cloudflared` the real client address / https flag arrive in headers.
        app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1)
    app.config.update(
        SECRET_KEY=_secret_key(data_dir),
        MAX_CONTENT_LENGTH=5 * 1024 * 1024,
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Lax",
        SESSION_COOKIE_SECURE=os.environ.get("SAVING_PLUS_HTTPS") == "1",
        SESSION_COOKIE_NAME="saving_plus",
        PERMANENT_SESSION_LIFETIME=timedelta(days=30),
        ALLOW_SIGNUP=os.environ.get("SAVING_PLUS_ALLOW_SIGNUP", "1") != "0",
        INVITE_CODE=os.environ.get("SAVING_PLUS_INVITE_CODE", ""),
        MAX_USERS=int(os.environ.get("SAVING_PLUS_MAX_USERS", "200")),
        LOCAL_MODE=bool(local),            # desktop app: one built-in user, no login screen
        DATA_DIR=str(data_dir),
    )
    app.session_interface = AutoSecureSessions()
    store = UserStore(data_dir)
    app.extensions["store"] = store
    login_throttle = Throttle(limit=5, window=600)     # per username + address
    ip_throttle = Throttle(limit=25, window=600)       # per address
    signup_throttle = Throttle(limit=5, window=3600)   # new accounts per address

    # ----------------------------------------------------------------- helpers
    def client_ip():
        return request.remote_addr or "?"

    def safe_next(target):
        """Only allow redirects to pages on this site."""
        if target and target.startswith("/") and not target.startswith("//"):
            return target
        return None

    def get_db():
        """The signed-in user's own database (one SQLite file per user)."""
        if "db" not in g:
            g.db = Database(store.user_db_path(g.user["id"]))
            g.db.process_recurring(today_iso())   # post any bills that fell due
        return g.db

    app.get_db = get_db

    @app.teardown_appcontext
    def close_db(_exc):
        db = g.pop("db", None)
        if db is not None:
            db.close()

    # ------------------------------------------------------- request pipeline
    def local_user():
        """Desktop mode: the one built-in account (created on first run)."""
        row = store.get(1)
        if row is None:
            uid, _err = store.create("local", secrets.token_urlsafe(24))
            row = store.get(uid)
        return row

    @app.before_request
    def guard():
        g.user = None
        if local:
            # Only this PC may talk to the app, and only under its own name. This blocks
            # "DNS rebinding" tricks where a web page tries to reach the local server.
            if request.host.rsplit(":", 1)[0] not in ("127.0.0.1", "localhost"):
                abort(400, "Not allowed.")
            if not session.get("uid") and request.endpoint != "static":
                session.clear()
                session.permanent = True
                session["uid"] = local_user()["id"]
                session["csrf"] = secrets.token_hex(16)
        uid = session.get("uid")
        if uid:
            g.user = store.get(uid)
            if g.user is None:
                session.clear()
        if request.method == "POST":
            sent = request.form.get("csrf") or request.headers.get("X-CSRF-Token", "")
            expected = session.get("csrf", "")
            if not expected or not hmac.compare_digest(sent, expected):
                abort(400, "Your page expired. Go back, refresh and try again.")
        endpoint = request.endpoint or ""
        if g.user is None and endpoint not in PUBLIC_ENDPOINTS:
            return redirect(url_for("login", next=request.full_path.rstrip("?")))

    @app.after_request
    def secure_headers(resp):
        resp.headers["X-Content-Type-Options"] = "nosniff"
        resp.headers["X-Frame-Options"] = "DENY"
        resp.headers["Referrer-Policy"] = "same-origin"
        resp.headers["Content-Security-Policy"] = (
            "default-src 'self'; img-src 'self' data:; style-src 'self' 'unsafe-inline'; "
            "script-src 'self'; form-action 'self'; frame-ancestors 'none'; base-uri 'none'")
        if g.get("user") is not None and request.endpoint != "static":
            resp.headers["Cache-Control"] = "no-store"   # never cache private pages
        return resp

    @app.context_processor
    def inject():
        db = get_db() if g.get("user") else None
        if "csrf" not in session:
            session["csrf"] = secrets.token_hex(16)
        return {
            "app_name": APP_NAME, "version": VERSION, "nav": NAV, "user": g.get("user"),
            "csrf_token": session["csrf"], "today": today_iso(), "currencies": CURRENCIES,
            "currency": db.get_setting("currency", "$") if db else "$",
            "endpoint": request.endpoint, "local_mode": local,
        }

    @app.template_filter("money")
    def money_filter(value, sign=False):
        db = get_db() if g.get("user") else None
        cur = db.get_setting("currency", "$") if db else "$"
        return format_money(value, cur, sign)

    app.add_template_filter(pretty_date, "pretty_date")

    @app.errorhandler(400)
    @app.errorhandler(404)
    @app.errorhandler(413)
    def friendly_error(err):
        message = {400: getattr(err, "description", "Bad request."),
                   404: "That page doesn't exist.",
                   413: "That file is too big (limit 5 MB)."}.get(err.code, "Error")
        return render_template("error.html", code=err.code, message=message), err.code

    @app.errorhandler(500)
    def server_error(_err):
        return render_template("error.html", code=500,
                               message="Something went wrong on our side."), 500

    # -------------------------------------------------------------- auth pages
    @app.get("/healthz")
    def healthz():
        return jsonify(status="ok", version=VERSION)

    @app.get("/manifest.webmanifest")
    def manifest():
        return jsonify(
            name=APP_NAME, short_name=APP_NAME, start_url="/", display="standalone",
            background_color="#f3f5f9", theme_color="#1f3a4d",
            icons=[{"src": url_for("static", filename="icon-192.png"), "sizes": "192x192",
                    "type": "image/png"},
                   {"src": url_for("static", filename="icon-512.png"), "sizes": "512x512",
                    "type": "image/png"}])

    def start_session(uid):
        session.clear()
        session.permanent = True
        session["uid"] = uid
        session["csrf"] = secrets.token_hex(16)

    @app.route("/login", methods=["GET", "POST"])
    def login():
        if g.user:
            return redirect(url_for("dashboard"))
        error = None
        if request.method == "POST":
            username = request.form.get("username", "").strip()
            password = request.form.get("password", "")
            key, ip = f"{client_ip()}|{username.lower()}", client_ip()
            if login_throttle.blocked(key) or ip_throttle.blocked(ip):
                wait = max(login_throttle.wait_minutes(key), ip_throttle.wait_minutes(ip))
                error = f"Too many tries. Please wait about {wait} minute(s)."
            else:
                uid = store.verify(username, password)
                if uid:
                    login_throttle.clear(key)
                    start_session(uid)
                    return redirect(safe_next(request.args.get("next")) or url_for("dashboard"))
                login_throttle.hit(key)
                ip_throttle.hit(ip)
                error = "Wrong username or password."
        return render_template("auth.html", mode="login", error=error,
                               signup=app.config["ALLOW_SIGNUP"])

    @app.route("/register", methods=["GET", "POST"])
    def register():
        if g.user:
            return redirect(url_for("dashboard"))
        if not app.config["ALLOW_SIGNUP"]:
            abort(404)
        error = None
        if request.method == "POST":
            username = request.form.get("username", "").strip()
            password = request.form.get("password", "")
            invite = app.config["INVITE_CODE"]
            if signup_throttle.blocked(client_ip()):
                error = "Too many sign-ups from this address. Try again later."
            elif invite and not hmac.compare_digest(request.form.get("invite", ""), invite):
                signup_throttle.hit(client_ip())
                error = "That invite code is not right."
            elif password != request.form.get("password2", ""):
                error = "The two passwords don't match."
            elif store.count() >= app.config["MAX_USERS"]:
                error = "This server is full right now."
            else:
                uid, error = store.create(username, password)
                if uid:
                    signup_throttle.hit(client_ip())
                    start_session(uid)
                    flash(f"Welcome to {APP_NAME}! Your account is ready.")
                    return redirect(url_for("dashboard"))
        return render_template("auth.html", mode="register", error=error,
                               needs_invite=bool(app.config["INVITE_CODE"]), signup=True)

    @app.post("/logout")
    def logout():
        session.clear()
        return redirect(url_for("login"))

    from .views import register_views
    register_views(app)
    from .assistant import (DEFAULT_MODEL, GEMINI_DEFAULT_MODEL, call_anthropic, call_gemini,
                            register_assistant)
    gem_key = os.environ.get("GEMINI_API_KEY", "").strip() or os.environ.get("GOOGLE_API_KEY", "").strip()
    ant_key = os.environ.get("ANTHROPIC_API_KEY", "").strip()
    provider = os.environ.get("SAVING_PLUS_AI_PROVIDER", "").strip().lower()
    if provider not in ("gemini", "anthropic"):
        provider = "anthropic" if ant_key or not gem_key else "gemini"
    app.config.update(
        AI_PROVIDER=provider,
        AI_API_KEY=gem_key if provider == "gemini" else ant_key,
        AI_MODEL=os.environ.get("SAVING_PLUS_AI_MODEL") or
        (GEMINI_DEFAULT_MODEL if provider == "gemini" else DEFAULT_MODEL),
        AI_DAILY_LIMIT=int(os.environ.get("SAVING_PLUS_AI_DAILY_LIMIT", "40")),
        AI_CALL=call_gemini if provider == "gemini" else call_anthropic)
    register_assistant(app)
    return app


def _secret_key(data_dir):
    """A random key that is created once and then reused (so logins survive restarts)."""
    path = Path(data_dir) / "secret.key"
    if not path.exists():
        path.write_text(secrets.token_hex(32))
        try:
            path.chmod(0o600)
        except OSError:
            pass
    return path.read_text().strip()
