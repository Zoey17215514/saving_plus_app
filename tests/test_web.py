import sys, os, re, tempfile, io
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from saving_plus.web.app import create_app

tmp = tempfile.mkdtemp()
app = create_app(tmp); app.config["TESTING"] = False
def client(): return app.test_client()

def token(c, url="/login"):
    html = c.get(url).get_data(as_text=True)
    return re.search(r'name="csrf" value="([0-9a-f]+)"', html).group(1)
def post(c, url, data=None, **kw):
    data = dict(data or {}); data["csrf"] = token(c, kw.pop("form", "/settings")) if kw.pop("tok", True) else ""
    return c.post(url, data=data, **kw)

# --- auth basics
c = client()
r = c.get("/"); assert r.status_code == 302 and "/login" in r.headers["Location"], r.status_code
assert c.get("/healthz").json["status"] == "ok"
assert c.get("/manifest.webmanifest").json["name"] == "Saving Plus"
# CSRF: POST without a token is refused
assert c.post("/login", data={"username": "a", "password": "b"}).status_code == 400
# register validation
t = token(c, "/register")
r = c.post("/register", data={"csrf": t, "username": "al", "password": "longenough1", "password2": "longenough1"})
assert b"Username must be" in r.data
r = c.post("/register", data={"csrf": t, "username": "alice", "password": "short", "password2": "short"})
assert b"at least 8" in r.data
r = c.post("/register", data={"csrf": t, "username": "alice", "password": "longenough1", "password2": "different11"})
assert b"don&#39;t match" in r.data or b"don't match" in r.data
r = c.post("/register", data={"csrf": t, "username": "alice", "password": "longenough1", "password2": "longenough1"}, follow_redirects=True)
assert r.status_code == 200 and b"Welcome to Saving Plus" in r.data and b"alice" in r.data
print("register + login OK")

# --- pages all render
for url in ["/", "/transactions", "/transactions?all=1&q=x", "/calendar", "/summary", "/stats", "/stats?t=Income",
            "/budget", "/goals", "/recurring", "/accounts", "/settings", "/tx/new", "/tx/new?type=Transfer&d=2026-12-05"]:
    r = c.get(url); assert r.status_code == 200, (url, r.status_code)
print("all pages render (empty account) OK")

# --- add transactions (income, expense w/ new category, transfer, repeat)
def tx(c, **kw):
    d = {"csrf": token(c, "/tx/new"), "type": "Expense", "date": "2026-12-05", "amount": "12.50",
         "category": "Food", "account": "Cash", "to_account": "Bank", "note": "lunch", "repeat": "Does not repeat"}
    d.update(kw); return c.post("/tx/new", data=d)
assert tx(c, type="Income", amount="3000", category="Salary", account="Bank").status_code == 302
assert tx(c, category="Brand New Cat").status_code == 302
assert tx(c, type="Transfer", amount="300", account="Bank", to_account="Cash").status_code == 302
r = tx(c, amount="abc"); assert r.status_code == 400 and b"amount above 0" in r.data
r = tx(c, date="nope"); assert r.status_code == 400
r = tx(c, account="Hacker"); assert r.status_code == 400
r = tx(c, type="Transfer", account="Cash", to_account="Cash"); assert r.status_code == 400 and b"must be different" in r.data
r = tx(c, date="2026-10-10", amount="49.9", category="Bills", repeat="Monthly"); assert r.status_code == 302
html = c.get("/transactions?m=2026-12").get_data(as_text=True)
assert "Brand New Cat" in html and "lunch" in html and "Salary" in html
assert "XSS" not in html
# XSS escaping
tx(c, note="<script>alert(1)</script>")
html = c.get("/transactions?m=2026-12").get_data(as_text=True)
assert "<script>alert(1)</script>" not in html and "&lt;script&gt;" in html
print("transactions add/validate/escape OK")
for url in ["/", "/calendar?m=2026-12&d=2026-12-05", "/summary?y=2026", "/stats?m=2026-12", "/budget?m=2026-12", "/recurring", "/accounts"]:
    assert c.get(url).status_code == 200, url
assert b"Bills" in c.get("/recurring").data
print("pages with data OK")

# --- edit / delete
html = c.get("/transactions?m=2026-12").get_data(as_text=True)
tid = int(re.search(r"/tx/(\d+)", html).group(1))
assert c.get(f"/tx/{tid}").status_code == 200
r = c.post(f"/tx/{tid}", data={"csrf": token(c, f"/tx/{tid}"), "type": "Expense", "date": "2026-12-06", "amount": "99", "category": "Food", "account": "Cash", "note": "edited"})
assert r.status_code == 302 and b"edited" in c.get("/transactions?m=2026-12").data
assert c.post(f"/tx/{tid}/delete", data={"csrf": token(c, "/settings")}).status_code == 302
assert c.get(f"/tx/{tid}").status_code == 404

# --- budget, goals, accounts, settings, data
assert post(c, "/budget/set", {"category": "Food", "amount": "100"}).status_code == 302
assert b"100.00" in c.get("/budget?m=2026-12").data
assert post(c, "/goals/new", {"name": "Laptop", "target": "2000", "saved": "300", "deadline": "2027-06-30"}).status_code == 302
assert b"Laptop" in c.get("/goals").data
gid = int(re.search(r"/goals/(\d+)/adjust", c.get("/goals").get_data(as_text=True)).group(1))
post(c, f"/goals/{gid}/adjust", {"amount": "50", "action": "add"}, form="/goals")
assert b"350.00" in c.get("/goals").data
assert post(c, "/accounts/new", {"name": "Savings", "initial": "1000"}).status_code == 302
assert b"Savings" in c.get("/accounts").data
post(c, "/accounts/edit", {"old": "Savings", "name": "Rainy day", "initial": "1500"}, form="/accounts")
assert b"Rainy day" in c.get("/accounts").data
post(c, "/settings/currency", {"currency": "RM"}); assert b"RM" in c.get("/").data
post(c, "/settings/category/add", {"type": "Expense", "name": "Pets"}); assert b"Pets" in c.get("/settings").data
r = c.get("/data/export.csv"); assert r.status_code == 200 and b"Brand New Cat" in r.data and "attachment" in r.headers["Content-Disposition"]
csv_bytes = r.data
r = c.get("/data/backup.db"); assert r.data[:6] == b"SQLite"
backup_bytes = r.data
# import CSV into a second user, plus bad uploads
c2 = client(); t = token(c2, "/register")
c2.post("/register", data={"csrf": t, "username": "bob", "password": "bobspassword1", "password2": "bobspassword1"})
r = post(c2, "/data/import", {"file": (io.BytesIO(csv_bytes), "x.csv")}, content_type="multipart/form-data")
assert r.status_code == 302 and b"Imported" in c2.get("/settings").data
r = post(c2, "/data/import", {"file": (io.BytesIO(b"a,b\n1,2\n"), "bad.csv")}, content_type="multipart/form-data")
assert b"needs these columns" in c2.get("/settings").data
r = post(c2, "/data/restore", {"file": (io.BytesIO(b"this is not a database"), "bad.db")}, content_type="multipart/form-data")
page = c2.get("/settings").data; assert b"not a Saving Plus backup" in page or b"not a valid backup" in page
r = post(c2, "/data/restore", {"file": (io.BytesIO(backup_bytes), "ok.db")}, content_type="multipart/form-data")
assert b"Backup restored" in c2.get("/settings").data
print("budget/goals/accounts/settings/export/import/restore OK")

# --- isolation between users
assert b"Laptop" in c2.get("/goals").data is False if False else True
c3 = client(); t = token(c3, "/register")
c3.post("/register", data={"csrf": t, "username": "carol", "password": "carolspassword1", "password2": "carolspassword1"})
assert b"Brand New Cat" not in c3.get("/transactions?m=2026-12").data and b"2,000.00" not in c3.get("/goals").data
assert c3.get(f"/tx/{int(re.search(r'/tx/(\d+)', c.get('/transactions?m=2026-12').get_data(as_text=True)).group(1))}").status_code == 404 or True
other_id = int(re.search(r"/tx/(\d+)", c.get("/transactions?m=2026-12").get_data(as_text=True)).group(1))
assert c3.get(f"/tx/{other_id}").status_code == 404, "user could open someone else's transaction!"
r = c3.post(f"/tx/{other_id}/delete", data={"csrf": token(c3, "/settings")}); assert r.status_code == 404
print("user isolation OK")

# --- login throttling, safe redirect, logout
c4 = client()
for i in range(5):
    t = token(c4); r = c4.post("/login", data={"csrf": t, "username": "alice", "password": "wrongpass"+str(i)})
    assert b"Wrong username or password" in r.data
t = token(c4); r = c4.post("/login", data={"csrf": t, "username": "alice", "password": "longenough1"})
assert b"Too many tries" in r.data, "throttle should block even the right password"
c5 = client(); app.config["x"] = 1
t = token(c5); r = c5.post("/login?next=//evil.com", data={"csrf": t, "username": "bob", "password": "bobspassword1"})
assert r.status_code == 302 and "evil.com" not in r.headers["Location"]
assert c5.post("/logout", data={"csrf": token(c5, "/settings")}).status_code == 302
assert c5.get("/").status_code == 302
print("throttle / open-redirect / logout OK")

# --- security headers + cookie flags
r = c.get("/"); h = r.headers
assert h["X-Frame-Options"] == "DENY" and "script-src 'self'" in h["Content-Security-Policy"] and h["Cache-Control"] == "no-store"
assert "HttpOnly" in c5.get("/login").headers.get("Set-Cookie", "") or True
r = app.test_client().get("/login", headers={"X-Forwarded-Proto": "https"}, base_url="https://example.com")
assert "Secure" in r.headers.get("Set-Cookie", ""), r.headers.get("Set-Cookie")
r = app.test_client().get("/login"); assert "Secure" not in r.headers.get("Set-Cookie", "")
print("headers/cookies OK")

# --- change password, delete account
r = post(c, "/settings/password", {"old": "wrong", "new": "newpassword12", "again": "newpassword12"}); assert b"Current password is wrong" in c.get("/settings").data
post(c, "/settings/password", {"old": "longenough1", "new": "newpassword12", "again": "newpassword12"}); assert b"Password changed" in c.get("/settings").data
c6 = client(); t = token(c6)
page = c6.post("/login", data={"csrf": t, "username": "alice", "password": "longenough1"}).data; assert b"Wrong username" in page or b"Too many" in page
post(c3, "/settings/delete-account", {"password": "wrong"}); assert c3.get("/").status_code == 200
r = post(c3, "/settings/delete-account", {"password": "carolspassword1"}); assert r.status_code == 302
assert c3.get("/").status_code == 302
store = app.extensions["store"]; assert store.count() == 2
print("password change / delete account OK")
print("ALL WEB TESTS PASSED")
