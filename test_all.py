"""python3 test_all.py — تلگرام و دیتابیس شبیه‌سازی‌شده‌اند."""
import app as web, config, engine, memory_db, runtime, tg

sent = []
tg.Bot.call = lambda self, m, **b: (sent.append((m, b)), {"ok": True, "result": {"username": "x"}})[1]
config.DEV_MODE, config.BASE_URL = True, "https://x"
c = web.create_app(memory_db.Database(), start=False).test_client()
g = {"nodes": [{"id": "a", "type": "command", "config": {"command": "age"}},
               {"id": "q", "type": "ask", "config": {"text": "age?", "name": "age", "kind": "number"}},
               {"id": "s", "type": "send", "config": {"text": "got {age}"}}],
     "edges": [{"from": "a", "port": "next", "to": "q"}, {"from": "q", "port": "next", "to": "s"}]}
assert engine.validate({"nodes": [], "edges": []})
assert c.put("/api/project", json=g).status_code == 200
assert c.post("/api/publish", json={"token": "1:a"}).status_code == 200
head = {"X-Telegram-Bot-Api-Secret-Token": config.secret("dev")}
for i, text in enumerate(["/age", "abc", "20", "20"]):
    up = {"update_id": min(i, 2), "message": {"chat": {"id": 5}, "from": {"id": 5}, "text": text}}
    assert c.post("/bot/dev", json=up, headers=head).status_code == 200
    while runtime.work_one():
        pass
texts = [b["text"] for m, b in sent if m == "sendMessage"]
assert texts[0] == "age?" and texts[-1] == "got 20" and len(texts) == 3, texts
assert c.get("/api/versions").json == [1]
assert c.post("/api/rollback/1").status_code == 200
assert c.post("/bot/dev", json=up).status_code == 403
def go(t, c, port="next", **saved):
    g = {"nodes": [{"id": "a", "type": "command", "config": {"command": "x"}}, {"id": "b", "type": t, "config": c},
                   {"id": "c", "type": "send", "config": {"text": "v={n}"}}],
         "edges": [{"from": "a", "port": "next", "to": "b"}, {"from": "b", "port": port, "to": "c"}]}
    assert engine.validate(g) == []
    return engine.run(g, {"kind": "message", "text": "/x"}, saved)[0]

assert go("math", {"name": "n", "value": "2"}, n="3")[0]["text"] == "v=5"
assert go("switch", {"left": "{n}", "case2": "b"}, "2", n="b")[0]["text"] == "v=b"
assert go("if", {"left": "{n}", "op": ">", "right": "9"}, "true", n="10")
assert go("video", {"url": "https://x/v.mp4"})[0]["method"] == "sendVideo"
sent.clear()
web.store.db.projects.update_one({"_id": "dev"}, {"$set": {"live": {"nodes": [{"id": "j", "type": "join", "config": {}}, {"id": "d", "type": "delete", "config": {}}], "edges": [{"from": "j", "port": "next", "to": "d"}]}}})
runtime.process("dev", {"message": {"message_id": 7, "chat": {"id": 5}, "from": {"id": 6}, "new_chat_members": [{"first_name": "A"}]}})
assert sent == [("deleteMessage", {"chat_id": 5, "message_id": 7})], sent
from data import Data
d = Data(memory_db.Database().records, "o", 1)
def rec(kind, **c):
    g = {"nodes": [{"id": "a", "type": "command", "config": {"command": "x"}}, {"id": "b", "type": kind, "config": {"table": "t", **c}}],
         "edges": [{"from": "a", "port": "next", "to": "b"}]}
    return engine.run(g, {"kind": "message", "text": "/x", "name": "Ali"}, {}, d)[1]
rec("rec_add", fields="who={name}")
assert rec("rec_find", field="who", value="Ali")["r_who"] == "Ali"
assert Data(d.coll, "o", 2).find("t", "", "", True) == []
rec("rec_update", field="who", value="Ali", fields="who=B")
assert d.all()[0]["data"] == {"who": "B"}
rec("rec_delete", field="who", value="B")
assert d.all() == []
assert c.post("/api/data", json={"table": "t", "data": {"a": "1"}}).status_code == 200
rid = c.get("/api/data").json[0]["_id"]
assert c.delete("/api/data/" + rid).status_code == 200 and c.get("/api/data").json == []
sim = c.post("/api/simulate", json={"graph": g, "kind": "message", "text": "/age", "variables": {}, "records": []})
assert sim.status_code == 200
print("ALL OK")
