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
print("ALL OK")
