"""Desktop (local mode) tests: no login, own data folder, AI key box, safe against other websites."""
import os, re, sys, tempfile, json
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from saving_plus.web.app import create_app

tmp = tempfile.mkdtemp()
app = create_app(tmp, local=True)
app.config["AI_DAILY_LIMIT"] = 100
c = app.test_client()
H = {"Host": "127.0.0.1:5555"}

def get(url, **kw): return c.get(url, base_url="http://127.0.0.1:5555", **kw)
def tok(): return re.search(r'name="csrf" value="([0-9a-f]+)"', get("/settings").get_data(as_text=True)).group(1)

# straight in, no login
r = get("/"); assert r.status_code == 200 and b"This PC" in r.data and b"Log out" not in r.data
assert get("/login").status_code == 302                          # login page just goes to the app
for url in ["/transactions", "/calendar", "/summary", "/stats", "/budget", "/goals", "/recurring", "/accounts", "/settings", "/assistant"]:
    assert get(url).status_code == 200, url
assert b"Change password" not in get("/settings").data
assert c.post("/settings/password", data={"csrf": tok()}, base_url="http://127.0.0.1:5555").status_code == 404
assert c.post("/settings/delete-account", data={"csrf": tok()}, base_url="http://127.0.0.1:5555").status_code == 404
print("local mode, no login OK")

# other hostnames are refused (DNS-rebinding protection)
assert c.get("/", base_url="http://evil.example.com").status_code == 400
assert c.get("/", base_url="http://192.168.1.5:5555").status_code == 400
# POST still needs the CSRF token
assert c.post("/tx/new", data={"type": "Expense"}, base_url="http://127.0.0.1:5555").status_code == 400
print("host check / csrf OK")

# data stays in the data folder; the same user comes back
assert os.path.exists(os.path.join(tmp, "users", "1.db"))
app2 = create_app(tmp, local=True); r2 = app2.test_client().get("/", base_url="http://localhost:1")
assert r2.status_code == 200
assert app.extensions["store"].count() == 1
print("data folder OK")

# AI key box: shown when no key, saved outside the database, works, removable
page = get("/assistant").get_data(as_text=True)
assert "Turn on the AI assistant" in page and "aistudio.google.com" in page
def key(**d): return c.post("/assistant/key", data={"csrf": tok(), **d}, base_url="http://127.0.0.1:5555")
assert key(provider="gemini", key="short").status_code == 302 and not os.path.exists(os.path.join(tmp, "ai_key.json"))
assert key(provider="gemini", key="has space in it 12345").status_code == 302 and not os.path.exists(os.path.join(tmp, "ai_key.json"))
assert key(provider="evil", key="AIza" + "x" * 30).status_code == 302 and not os.path.exists(os.path.join(tmp, "ai_key.json"))
assert key(provider="gemini", key="AIza" + "x" * 30).status_code == 302
saved = json.load(open(os.path.join(tmp, "ai_key.json"))); assert saved["provider"] == "gemini"
page = get("/assistant").get_data(as_text=True)
assert "chat-form" in page and "Turn on the AI assistant" not in page and "improve Google" in page
# the key must never be inside the exported backup or CSV
bk = get("/data/backup.db").data; assert b"AIza" not in bk and b"AIza" not in get("/data/export.csv").data

seen = {}
def fake(payload, k):
    seen["key"] = k; seen["model"] = payload["model"]
    return {"candidates": [{"content": {"parts": [{"functionCall": {"name": "add_transaction", "args": {
        "date": "2026-12-24", "type": "Expense", "amount": 3, "category": "Food", "account": "Cash"}}}]}}]} \
        if "functionResponse" not in json.dumps(payload["contents"]) else \
        {"candidates": [{"content": {"parts": [{"text": "Added."}]}}]}
import saving_plus.web.assistant as A
A.call_gemini = fake                       # the saved key picks Gemini -> use the fake
r = c.post("/assistant/send", json={"message": "coffee 3"}, headers={"X-CSRF-Token": tok()}, base_url="http://127.0.0.1:5555").get_json()
assert r["reply"] == "Added." and seen["key"] == "AIza" + "x" * 30 and seen["model"] == "gemini-3.5-flash-lite", r
assert b"Food" in get("/transactions?m=2026-12").data
assert key(remove="1").status_code == 302 and not os.path.exists(os.path.join(tmp, "ai_key.json"))
assert b"Turn on the AI assistant" in get("/assistant").data
print("AI key box OK")

# server (hosted) mode is unchanged: login required, key route hidden
srv = create_app(tempfile.mkdtemp()); sc = srv.test_client()
assert sc.get("/").status_code == 302 and sc.post("/assistant/key", data={}).status_code in (302, 400)
print("ALL DESKTOP TESTS PASSED")
