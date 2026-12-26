"""ورودی برنامه. اجرا: gunicorn app:app --workers 1 --threads 8"""
import hashlib, hmac, json, logging, os, threading, time
from urllib.parse import parse_qsl
from flask import Flask, request, jsonify, send_file, abort
import config, db as store, engine, publish, runtime, tg, memory_db, ai, requests
from data import Data
from registry import NODES, TRIGGERS

logging.basicConfig(level=logging.INFO)

def user():
    if config.DEV_MODE:
        return "dev"
    data = dict(parse_qsl(request.headers.get("X-Init-Data", "")))
    got = data.pop("hash", "")
    key = hmac.new(b"WebAppData", config.BOT_TOKEN.encode(), hashlib.sha256).digest()
    check = "\n".join(f"{k}={v}" for k, v in sorted(data.items()))
    good = hmac.new(key, check.encode(), hashlib.sha256).hexdigest()
    if not hmac.compare_digest(got.encode(), good.encode()) or time.time() - int(data.get("auth_date", 0)) > 86400:
        raise publish.ApiError("از داخل تلگرام وارد شوید", 401)
    return str(json.loads(data["user"])["id"])

def create_app(database=None, start=True):
    if database is None and not config.DEV_MODE:
        config.require()
    store.init(database)
    app = Flask(__name__)
    app.config["MAX_CONTENT_LENGTH"] = 200_000
    started, guard = set(), threading.Lock()

    @app.before_request
    def ensure_worker():  # ترد را در همان پروسه‌ی پاسخ‌دهنده بساز (preload در Render)
        with guard:
            if start and os.getpid() not in started:
                runtime.start_worker()
                started.add(os.getpid())

    @app.errorhandler(publish.ApiError)
    def api_error(e):
        return jsonify(detail=str(e)), e.code

    def hook_ok(secret):
        given = request.headers.get("X-Telegram-Bot-Api-Secret-Token", "")
        if not hmac.compare_digest(given.encode(), secret.encode()):
            abort(403)
        return request.get_json()

    @app.get("/")
    def index():
        return send_file("index.html")

    @app.post("/studio")
    def studio_hook():
        msg = hook_ok(config.secret("studio")).get("message", {})
        if msg.get("text", "").startswith("/start"):
            tg.Bot(config.BOT_TOKEN).call("sendMessage", chat_id=msg["chat"]["id"], text="Bot Studio", reply_markup={
                "inline_keyboard": [[{"text": "باز کردن استودیو", "web_app": {"url": config.BASE_URL}}]]})
        return "ok"

    @app.post("/bot/<owner>")
    def bot_hook(owner):
        update = hook_ok(config.secret(owner))
        runtime.enqueue(owner, update)
        return "ok"

    @app.get("/api/project")
    def load():
        p = store.db.projects.find_one({"_id": user()})
        return jsonify(graph=p["draft"] if p else {"nodes": [], "edges": []},
                       nodes={k: [v[0], v[1], v[2], v[3], v[4]] for k, v in NODES.items()})

    @app.put("/api/project")
    def save():
        store.db.projects.update_one({"_id": user()}, {"$set": {"draft": request.get_json()}}, upsert=True)
        return jsonify(ok=True)

    @app.post("/api/simulate")
    def simulate():
        user()
        s = request.get_json()
        if errors := engine.validate(s["graph"]):
            raise publish.ApiError("، ".join(errors), 422)
        temp = memory_db.Database().records
        for r in s.get("records", [])[:200]:
            temp.insert_one(r)
        out, variables = engine.run(s["graph"], {"kind": s["kind"], "text": s["text"], "name": "کاربر آزمایشی"}, s["variables"], Data(temp, "sim", "me"))
        for _ in range(5):
            waits = [m for m in out if "delay" in m]
            if not waits:
                break
            more, variables = engine.run(s["graph"], {"kind": "resume", "text": ""}, variables,
                                         Data(temp, "sim", "me"), resume=waits[-1]["resume"])
            waits[-1].pop("delay")
            out += more
        return jsonify(messages=out, variables=variables, records=list(temp.find()))

    recent = {}

    @app.post("/api/ai")
    def copilot():
        owner, body = user(), request.get_json()
        if not (config.AI_BASE_URL and config.AI_API_KEY and config.AI_MODEL):
            raise publish.ApiError("هوش مصنوعی تنظیم نشده (AI_BASE_URL, AI_API_KEY, AI_MODEL)")
        recent[owner] = [t for t in recent.get(owner, []) if time.time() - t < 60]
        if len(recent[owner]) >= 5:
            raise publish.ApiError("کمی صبر کنید", 429)
        recent[owner].append(time.time())
        try:
            return jsonify(ai.propose(str(body.get("prompt", ""))[:2000], body["graph"]))
        except (ValueError, KeyError, requests.RequestException) as e:
            logging.warning("ai failed: %s", e)
            raise publish.ApiError("دستیار پاسخ معتبری نداد؛ دوباره تلاش کنید", 502)

    @app.post("/api/check")
    def check():
        user()
        g = request.get_json()
        issues = engine.validate(g)
        if not issues:
            linked = {e["to"] for e in g["edges"]}
            flows = {n["config"].get("flow") for n in g["nodes"] if n["type"] == "sub"}
            for n in g["nodes"]:
                if n["type"] not in TRIGGERS and n["id"] not in linked:
                    issues.append(f"«{NODES[n['type']][0]}» به هیچ مسیری وصل نیست")
                if n["type"] == "call" and n["config"].get("flow") not in flows:
                    issues.append("زیرگردش‌کار با این نام وجود ندارد")
        return jsonify(issues)

    @app.get("/api/logs")
    def logs():
        return jsonify([x["msg"] for x in store.db.logs.find({"owner": user()}).sort("t", -1).limit(5)])

    @app.get("/api/data")
    def data_list():
        return jsonify([{k: r[k] for k in ("_id", "table", "data")} for r in Data(store.db.records, user()).all()[:500]])

    @app.post("/api/data")
    def data_add():
        body, table = request.get_json(), None
        table, values = str(body.get("table", "")).strip(), body.get("data")
        if not table or not isinstance(values, dict) or not values:
            raise publish.ApiError("نام جدول و دست‌کم یک فیلد لازم است")
        Data(store.db.records, user()).add(table, {str(k): str(v)[:1000] for k, v in values.items()})
        return jsonify(ok=True)

    @app.delete("/api/data/<rid>")
    def data_delete(rid):
        Data(store.db.records, user()).delete(rid)
        return jsonify(ok=True)

    @app.post("/api/publish")
    def do_publish():
        return jsonify(username=publish.publish(user(), request.get_json()["token"]))

    @app.get("/api/versions")
    def versions():
        return jsonify([v["no"] for v in store.db.versions.find({"owner": user()}).sort("no", -1).limit(20)])

    @app.post("/api/rollback/<int:no>")
    def do_rollback(no):
        publish.rollback(user(), no)
        return jsonify(ok=True)

    if start and not config.DEV_MODE:
        r = tg.Bot(config.BOT_TOKEN).call("setWebhook", url=f"{config.BASE_URL}/studio", secret_token=config.secret("studio"))
        if not r.get("ok"):
            raise RuntimeError("setWebhook استودیو ناموفق: " + str(r.get("description")))
    return app

def __getattr__(name):  # gunicorn app:app
    if name == "app":
        globals()["app"] = create_app()
        return globals()["app"]
    raise AttributeError(name)
