"""Tests for the AI assistant. A scripted fake replaces the Anthropic API (no key or network needed)."""
import os, re, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from saving_plus.web.app import create_app
from saving_plus.web.assistant import clean_history

app = create_app(tempfile.mkdtemp())
app.config.update(AI_API_KEY="test-key", AI_DAILY_LIMIT=500)
SEEN = []          # payloads the "AI" received


def script(*turns):
    """turns: each is a list of tool calls [(name, input)] or a plain text string."""
    it = iter(turns)
    def fake(payload, key):
        SEEN.append(payload)
        t = next(it)
        if isinstance(t, str):
            return {"stop_reason": "end_turn", "content": [{"type": "text", "text": t}]}
        return {"stop_reason": "tool_use", "content": [
            {"type": "tool_use", "id": f"tu{i}", "name": n, "input": a} for i, (n, a) in enumerate(t)]}
    app.config["AI_CALL"] = fake


def login(name):
    c = app.test_client()
    t = re.search(r'name="csrf" value="([0-9a-f]+)"', c.get("/register").get_data(as_text=True)).group(1)
    c.post("/register", data={"csrf": t, "username": name, "password": "password123", "password2": "password123"})
    return c

def tok(c): return re.search(r'name="csrf" value="([0-9a-f]+)"', c.get("/settings").get_data(as_text=True)).group(1)
def say(c, msg, history=None):
    return c.post("/assistant/send", json={"message": msg, "history": history or []}, headers={"X-CSRF-Token": tok(c)})
def act(c, path): return c.post(path, json={}, headers={"X-CSRF-Token": tok(c)})
def rows(c): return [l for l in c.get("/transactions?all=1&m=2026-12").get_data(as_text=True).split("\n")]

c = login("ann")
assert c.get("/assistant").status_code == 200 and b"chat-form" in c.get("/assistant").data

# --- security: CSRF + login required
assert app.test_client().post("/assistant/send", json={"message": "x"}).status_code in (302, 400)
assert c.post("/assistant/send", json={"message": "hi"}).status_code == 400          # no CSRF header

# --- add two records in one message
script([("add_transaction", {"date": "2026-12-24", "type": "Expense", "amount": 12.5, "category": "Food", "account": "Cash", "note": "lunch"}),
        ("add_transaction", {"date": "2026-12-25", "type": "Income", "amount": 3000, "category": "Salary", "account": "Bank"})],
       "Added lunch and salary.")
r = say(c, "lunch 12.50 yesterday and salary 3000 tomorrow").get_json()
assert r["reply"] == "Added lunch and salary." and len(r["changes"]) == 2 and all(x["url"] for x in r["changes"]), r
d = app.get_db  # noqa
assert "Today is" in SEEN[0]["system"] and "Cash" in SEEN[0]["system"] and SEEN[0]["tools"]
html = c.get("/transactions?m=2026-12").get_data(as_text=True)
assert "lunch" in html and "Salary" in html
print("add via AI OK")

# --- undo removes what was added
assert act(c, "/assistant/undo").get_json()["ok"]
html = c.get("/transactions?m=2026-12").get_data(as_text=True)
assert "lunch" not in html and "Salary" not in html
assert act(c, "/assistant/undo").status_code == 400
print("undo add OK")

# --- bad tool input is reported back to the model, nothing is saved
script([("add_transaction", {"date": "2026-12-24", "type": "Expense", "amount": -5, "category": "Food", "account": "Nope"})], "Sorry, that account doesn't exist.")
r = say(c, "bad").get_json()
assert r["changes"] == [] and "Sorry" in r["reply"]
tool_result = SEEN[-1]["messages"][-1]["content"][0]["content"]
assert tool_result.startswith("Not added"), tool_result
print("validation fed back to model OK")

# --- find + update, then undo restores the old values
script([("add_transaction", {"date": "2026-12-20", "type": "Expense", "amount": 4, "category": "Food", "account": "Cash", "note": "coffee"})], "ok")
say(c, "coffee 4")
tid = int(re.search(r"/tx/(\d+)", c.get("/transactions?m=2026-12").get_data(as_text=True)).group(1))
script([("find_transactions", {"text": "coffee"})], [("update_transaction", {"id": tid, "amount": 5.2, "note": "latte"})], "Changed to 5.20.")
r = say(c, "change coffee to 5.20").get_json()
assert [x["op"] for x in r["changes"]] == ["updated"], r
assert '"coffee"' in SEEN[-1]["messages"][2]["content"][0]["content"]
page = c.get(f"/tx/{tid}").get_data(as_text=True)
assert "5.2" in page and "latte" in page
act(c, "/assistant/undo")
page = c.get(f"/tx/{tid}").get_data(as_text=True)
assert 'value="4.0"' in page or 'value="4"' in page or "4.00" in page, "undo should restore amount"
assert "coffee" in page and "latte" not in page
print("find/update/undo OK")

# --- delete needs confirmation
script([("delete_transactions", {"ids": [tid, 99999]})], "Press Confirm to delete the coffee record.")
r = say(c, "delete the coffee").get_json()
assert r["pending"] and r["pending"]["ids"] == [tid]
assert c.get(f"/tx/{tid}").status_code == 200, "must not delete before confirm"
j = act(c, "/assistant/confirm-delete").get_json()
assert j["changes"][0]["op"] == "deleted" and c.get(f"/tx/{tid}").status_code == 404
assert act(c, "/assistant/confirm-delete").status_code == 400          # can't confirm twice
act(c, "/assistant/undo")                                               # undo brings it back
assert "coffee" in c.get("/transactions?m=2026-12").get_data(as_text=True)
# cancel path
tid2 = int(re.search(r"/tx/(\d+)", c.get("/transactions?m=2026-12").get_data(as_text=True)).group(1))
script([("delete_transactions", {"ids": [tid2]})], "Confirm?")
say(c, "delete it"); act(c, "/assistant/cancel-delete")
assert act(c, "/assistant/confirm-delete").status_code == 400 and c.get(f"/tx/{tid2}").status_code == 200
# a new message discards any old pending deletion
script([("delete_transactions", {"ids": [tid2]})], "Confirm?"); say(c, "delete it")
script("Hello!"); say(c, "hi")
assert act(c, "/assistant/confirm-delete").status_code == 400
print("delete confirm/cancel/undo OK")

# --- budget + summary + new category
script([("set_budget", {"category": "Food", "amount": 300}), ("get_summary", {"month": "2026-12"}),
        ("add_transaction", {"date": "2026-12-22", "type": "Expense", "amount": 9, "category": "Pets", "account": "Cash"})], "Done.")
r = say(c, "budget").get_json()
assert "Budget for Food" in r["changes"][0]["text"]
assert "Pets" in c.get("/settings").get_data(as_text=True) and b"300.00" in c.get("/budget?m=2026-12").data
print("budget/summary/category OK")

# --- transfer
script([("add_transaction", {"date": "2026-12-23", "type": "Transfer", "amount": 100, "account": "Bank", "to_account": "Cash"})], "ok")
assert len(say(c, "move 100").get_json()["changes"]) == 1
script([("add_transaction", {"date": "2026-12-23", "type": "Transfer", "amount": 100, "account": "Bank", "to_account": "Bank"})], "no")
assert say(c, "bad move").get_json()["changes"] == []

# --- isolation: another user cannot touch ann's data, and has an empty undo
b = login("ben")
assert act(b, "/assistant/undo").status_code == 400 and act(b, "/assistant/confirm-delete").status_code == 400
script([("find_transactions", {"text": "coffee"})], "none")
say(b, "find coffee")
assert '"count": 0' in SEEN[-1]["messages"][-1]["content"][0]["content"]
print("isolation OK")

# --- limits + errors
assert say(c, "x" * 1001).status_code == 400 and say(c, "  ").status_code == 400
def boom(p, k): raise RuntimeError("Could not reach the AI service. Try again in a moment.")
app.config["AI_CALL"] = boom
r = say(c, "hello"); assert r.status_code == 502 and "Could not reach" in r.get_json()["error"]
script(*(["hi"] * 20))
app.config["AI_DAILY_LIMIT"] = 1
codes = [say(c, "hi").status_code for _ in range(8)]
assert 429 in codes, codes
app.config["AI_API_KEY"] = ""
assert say(b, "hi").status_code == 503 and b"not switched on" in b.get("/assistant").data
app.config["AI_API_KEY"] = "test-key"
print("limits/errors OK")

# --- history cleaning
assert clean_history([{"role": "assistant", "text": "a"}, {"role": "user", "text": "u"}, {"role": "user", "text": "v"},
                      {"role": "assistant", "text": "b"}, {"role": "evil", "text": "z"}, {"role": "user", "text": "last"}]) \
    == [{"role": "user", "text": "u\nv"}, {"role": "assistant", "text": "b"}]
assert clean_history("junk") == [] and clean_history([None, 5]) == []
print("ALL ASSISTANT TESTS PASSED")
