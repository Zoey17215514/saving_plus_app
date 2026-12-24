"""Gemini provider tests. A scripted fake returns Gemini-shaped replies (no key or network needed)."""
import os, re, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

# provider selection from environment
for k in ("ANTHROPIC_API_KEY", "GEMINI_API_KEY", "GOOGLE_API_KEY", "SAVING_PLUS_AI_PROVIDER", "SAVING_PLUS_AI_MODEL"):
    os.environ.pop(k, None)
from saving_plus.web.app import create_app
a = create_app(tempfile.mkdtemp()); assert a.config["AI_API_KEY"] == "" and a.config["AI_PROVIDER"] == "anthropic"
os.environ["GEMINI_API_KEY"] = "g-key"
a = create_app(tempfile.mkdtemp())
assert a.config["AI_PROVIDER"] == "gemini" and a.config["AI_MODEL"] == "gemini-3.5-flash-lite" and a.config["AI_API_KEY"] == "g-key"
os.environ["ANTHROPIC_API_KEY"] = "a-key"
assert create_app(tempfile.mkdtemp()).config["AI_PROVIDER"] == "anthropic"
os.environ["SAVING_PLUS_AI_PROVIDER"] = "gemini"
assert create_app(tempfile.mkdtemp()).config["AI_PROVIDER"] == "gemini"
os.environ.pop("ANTHROPIC_API_KEY"); os.environ.pop("SAVING_PLUS_AI_PROVIDER")
print("provider selection OK")

app = create_app(tempfile.mkdtemp()); app.config["AI_DAILY_LIMIT"] = 500
SEEN = []
def script(*turns):
    it = iter(turns)
    def fake(payload, key):
        SEEN.append({"model": payload["model"], "n": len(payload["contents"]), "payload": payload})
        t = next(it)
        if isinstance(t, dict):
            return t
        if isinstance(t, str):
            return {"candidates": [{"content": {"role": "model", "parts": [{"text": t}]}}]}
        return {"candidates": [{"content": {"role": "model", "parts": [
            {"functionCall": {"name": n, "args": args}, "thoughtSignature": "sig123"} for n, args in t]}}]}
    app.config["AI_CALL"] = fake

def login(name):
    c = app.test_client()
    t = re.search(r'name="csrf" value="([0-9a-f]+)"', c.get("/register").get_data(as_text=True)).group(1)
    c.post("/register", data={"csrf": t, "username": name, "password": "password123", "password2": "password123"})
    return c
def tok(c): return re.search(r'name="csrf" value="([0-9a-f]+)"', c.get("/settings").get_data(as_text=True)).group(1)
def say(c, msg, history=None): return c.post("/assistant/send", json={"message": msg, "history": history or []}, headers={"X-CSRF-Token": tok(c)})
def act(c, path): return c.post(path, json={}, headers={"X-CSRF-Token": tok(c)})

c = login("gem")
# not configured -> page explains, send refused
app.config["AI_API_KEY"] = ""
assert b"GEMINI_API_KEY" in c.get("/assistant").data and say(c, "hi").status_code == 503
app.config.update(AI_API_KEY="g-key", AI_PROVIDER="gemini", AI_MODEL="gemini-3.5-flash-lite")
page = c.get("/assistant").get_data(as_text=True)
assert "improve Google" in page

# add: functionCall -> functionResponse -> final text
script([("add_transaction", {"date": "2026-12-24", "type": "Expense", "amount": 12.5, "category": "Food", "account": "Cash", "note": "lunch"})], "Added lunch.")
r = say(c, "lunch 12.50", history=[{"role": "user", "text": "hi"}, {"role": "assistant", "text": "hello"}]).get_json()
assert r["reply"] == "Added lunch." and len(r["changes"]) == 1, r
p0, p1 = SEEN[0]["payload"], SEEN[1]["payload"]
assert SEEN[0]["model"] == "gemini-3.5-flash-lite" and "functionDeclarations" in p0["tools"][0] and "Today is" in p0["systemInstruction"]["parts"][0]["text"]
assert [x["role"] for x in p0["contents"][:3]] == ["user", "model", "user"]        # assistant -> model
last = p1["contents"]
assert last[-2]["role"] == "model" and last[-2]["parts"][0]["thoughtSignature"] == "sig123"   # echoed back unchanged
fr = last[-1]["parts"][0]["functionResponse"]
assert last[-1]["role"] == "user" and fr["name"] == "add_transaction" and fr["response"]["result"].startswith("Added record")
assert "lunch" in c.get("/transactions?m=2026-12").get_data(as_text=True)
act(c, "/assistant/undo"); assert "lunch" not in c.get("/transactions?m=2026-12").get_data(as_text=True)
print("gemini add/undo OK")

# several calls in one turn, thought text is not shown
script({"candidates": [{"content": {"role": "model", "parts": [
            {"text": "internal thinking", "thought": True},
            {"functionCall": {"name": "add_transaction", "args": {"date": "2026-12-20", "type": "Income", "amount": 50, "category": "Salary", "account": "Bank"}}},
            {"functionCall": {"name": "add_transaction", "args": {"date": "2026-12-21", "type": "Expense", "amount": 5, "category": "Food", "account": "Cash"}}}]}}]},
       {"candidates": [{"content": {"role": "model", "parts": [{"text": "hidden", "thought": True}, {"text": "Both added."}]}}]})
r = say(c, "two things").get_json()
assert r["reply"] == "Both added." and len(r["changes"]) == 2
assert len(SEEN[-1]["payload"]["contents"][-1]["parts"]) == 2                       # both responses in one turn
print("gemini multi-call/thought OK")

# find + update + delete confirm
script([("find_transactions", {"text": "Salary"})], "x")
say(c, "find")
tid = int(re.search(r"/tx/(\d+)", c.get("/transactions?m=2026-12").get_data(as_text=True)).group(1))
script([("update_transaction", {"id": tid, "amount": 77})], "Updated.")
assert say(c, "update").get_json()["changes"][0]["op"] == "updated"
script([("delete_transactions", {"ids": [tid]})], "Press Confirm.")
assert say(c, "delete").get_json()["pending"]["ids"] == [tid] and c.get(f"/tx/{tid}").status_code == 200
assert act(c, "/assistant/confirm-delete").get_json()["changes"][0]["op"] == "deleted" and c.get(f"/tx/{tid}").status_code == 404
print("gemini find/update/delete OK")

# blocked / empty answer and errors
script({"candidates": [], "promptFeedback": {"blockReason": "SAFETY"}})
r = say(c, "x"); assert r.status_code == 502 and "blocked" in r.get_json()["error"]
def boom(p, k): raise RuntimeError("The free AI limit was reached for now. Wait a minute and try again.")
app.config["AI_CALL"] = boom
r = say(c, "x"); assert r.status_code == 502 and "free AI limit" in r.get_json()["error"]
# endless tool loop stops
script(*([[("get_summary", {"month": "2026-12"})]] * 20))
assert "stuck" in say(c, "loop").get_json()["reply"]
print("ALL GEMINI TESTS PASSED")
