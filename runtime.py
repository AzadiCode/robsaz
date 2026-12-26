"""صف Update و اجرای ربات‌های منتشرشده."""
import logging, threading, time, uuid
import engine, tg, db as store
from data import Data

log = logging.getLogger("studio")
wake = threading.Event()

def enqueue(owner, update):
    p = store.db.projects.find_one({"_id": owner})
    bot_id = store.decrypt(p["token"]).split(":")[0]
    try:
        store.db.queue.insert_one({"_id": f"{owner}:{bot_id}:{update['update_id']}", "owner": owner,
                                   "update": update, "status": "new", "run_at": 0})
    except store.DuplicateKeyError:
        return
    wake.set()

def later(owner, update, seconds):
    store.db.queue.insert_one({"_id": uuid.uuid4().hex, "owner": owner, "update": update,
                               "status": "new", "run_at": time.time() + seconds})

def process(owner, update):
    p = store.db.projects.find_one({"_id": owner})
    cb = update.get("callback_query")
    msg = cb.get("message") if cb else update.get("message")
    if not p or not msg:
        return
    bot = tg.Bot(store.decrypt(p["token"]))
    sender, chat = (cb or msg).get("from", {}), msg["chat"]["id"]
    key = f"{owner}:{bot.token.split(':')[0]}:{chat}:{sender.get('id')}"
    saved = store.db.vars.find_one({"_id": key})
    store.db.users.update_one({"_id": f"{owner}:{chat}"}, {"$set": {"owner": owner, "chat": chat}}, upsert=True)
    if "say" in update:
        bot.call("sendMessage", chat_id=chat, text=update["say"])
        return
    event = {"kind": "callback" if cb else "message", "name": sender.get("first_name", ""),
             "text": cb.get("data", "") if cb else msg.get("text", ""),
             "contact": msg.get("contact", {}).get("phone_number", ""),
             "file": (msg.get("document") or (msg.get("photo") or [{}])[-1]).get("file_id", "")}
    if joined := (not cb and msg.get("new_chat_members")):
        event.update(kind="join", name=joined[0].get("first_name", ""))
    out, variables = engine.run(p["live"], event, {**(saved["data"] if saved else {}), "user_id": str(sender.get("id"))},
                                Data(store.db.records, owner, sender.get("id")), resume=update.get("resume"))
    store.db.vars.update_one({"_id": key}, {"$set": {"data": variables}}, upsert=True)
    if cb:
        bot.call("answerCallbackQuery", callback_query_id=cb["id"])
    for m in out:
        extra = {"reply_markup": {"inline_keyboard": [[{"text": b, "callback_data": d}] for b, d in zip(m["buttons"], m.get("data", m["buttons"]))]}} if m["buttons"] else {}
        if "delay" in m:
            if update.get("hops", 0) < 50:
                later(owner, {**update, "resume": m["resume"], "hops": update.get("hops", 0) + 1}, m["delay"])
            continue
        if "broadcast" in m:
            for i, u in enumerate(list(store.db.users.find({"owner": owner}))[:1000]):
                later(owner, {"message": {"chat": {"id": u["chat"]}}, "say": m["broadcast"]}, i * 0.1)
            continue
        if "method" in m:
            params = {"chat_id": chat, **m["params"]}
            if m.get("copy"):
                params.update(from_chat_id=chat, message_id=msg["message_id"])
            if m["target"]:
                params["message_id"] = msg["message_id"]
            r = bot.call(m["method"], **params)
        elif "photo" in m:
            r = bot.call("sendPhoto", chat_id=chat, photo=m["photo"], caption=m["text"], **extra)
        else:
            r = bot.call("sendMessage", chat_id=chat, text=m["text"], **extra)
        if not r.get("ok"):
            log.error("send failed: %s", r.get("description"))
            store.db.logs.insert_one({"_id": uuid.uuid4().hex, "owner": owner, "t": time.time(),
                                      "msg": str(r.get("description"))[:200]})

def work_one():
    item = store.db.queue.find_one_and_update({"status": "new", "run_at": {"$lte": time.time()}}, {"$set": {"status": "run"}})
    if not item:
        return False
    status = "done"
    try:
        process(item["owner"], item["update"])
    except Exception:
        log.exception("update failed")
        status = "failed"
    store.db.queue.update_one({"_id": item["_id"]}, {"$set": {"status": status}})
    return True

def start_worker():
    def loop():
        while True:
            try:
                if not work_one():
                    wake.wait(2)
                    wake.clear()
            except Exception:
                log.exception("queue error")
                time.sleep(2)
    threading.Thread(target=loop, daemon=True).start()
