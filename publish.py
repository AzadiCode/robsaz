"""توکن، Webhook و نسخه‌ها."""
import config, tg, db as store
from validate import validate

class ApiError(Exception):
    def __init__(self, message, code=400):
        super().__init__(message)
        self.code = code

def publish(owner, token):
    p = store.db.projects.find_one({"_id": owner})
    if not p:
        raise ApiError("ابتدا پروژه را ذخیره کنید")
    if errors := validate(p["draft"]):
        raise ApiError("، ".join(errors), 422)
    bot = tg.Bot(token)
    me = bot.call("getMe")
    if not me.get("ok"):
        raise ApiError(me.get("description", "توکن نامعتبر"))
    hook = bot.call("setWebhook", url=f"{config.BASE_URL}/bot/{owner}", secret_token=config.secret(owner),
                    allowed_updates=["message", "callback_query"])
    if not hook.get("ok"):
        raise ApiError(hook.get("description", "setWebhook ناموفق"))
    no = store.db.versions.count_documents({"owner": owner}) + 1
    store.db.versions.insert_one({"_id": f"{owner}:{no}", "owner": owner, "no": no, "graph": p["draft"]})
    store.db.projects.update_one({"_id": owner}, {"$set": {"live": p["draft"], "token": store.encrypt(token)}})
    return me["result"]["username"]

def rollback(owner, no):
    v = store.db.versions.find_one({"_id": f"{owner}:{no}"})
    if not v:
        raise ApiError("نسخه پیدا نشد", 404)
    store.db.projects.update_one({"_id": owner}, {"$set": {"live": v["graph"]}})
