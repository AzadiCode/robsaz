"""One executor per action node: returns the next port, or None to pause the branch."""
import re, json, socket, ipaddress
from urllib.parse import urlsplit, quote
import requests
from datetime import datetime, timezone, timedelta

def render(text, variables):
    return re.sub(r"\{(\w+)\}", lambda m: str(variables.get(m[1], "")), str(text))

def message(c, v, photo=""):
    buttons = [b.strip() for b in c.get("buttons", "").split(",") if b.strip()]
    text = render(c.get("text", ""), v)[:1024 if photo else 4096]
    return {"text": text or ("" if photo else "…"), "buttons": buttons, **({"photo": photo} if photo else {})}

def send(node, v, out):
    out.append(message(node["config"], v))
    return "next"

def photo(node, v, out):
    out.append(message(node["config"], v, render(node["config"]["url"], v)))
    return "next"

def ask(node, v, out):
    out.append(message({"text": node["config"]["text"]}, v))
    v["_wait"] = node["id"]

def set_(node, v, out):
    v[node["config"]["name"]] = render(node["config"].get("value", ""), v)[:4096]
    return "next"

def if_(node, v, out):
    c = node["config"]
    a, b = render(c["left"], v), render(c.get("right", ""), v)
    if c.get("op") in (">", "<"):
        try:
            x, y = float(a), float(b)
        except ValueError:
            return "false"
        return "true" if (x > y if c["op"] == ">" else x < y) else "false"
    ok = b in a if c.get("op") == "contains" else (a != b if c.get("op") == "!=" else a == b)
    if c.get("join") in ("and", "or"):
        other = render(c.get("left2", ""), v) == render(c.get("right2", ""), v)
        ok = (ok and other) if c["join"] == "and" else (ok or other)
    return "true" if ok else "false"

def action(method, preview, target=False, **params):
    return {"method": method, "params": params, "text": preview, "buttons": [], "target": target}

def media(node, v, out):
    kind, c = node["type"], node["config"]
    url, caption = render(c["url"], v), render(c.get("text", ""), v)[:1024]
    method = "send" + kind.title()
    out.append(action(method, f"[{kind}] {url} {caption}", **{kind: url, "caption": caption}))
    return "next"

def location(node, v, out):
    try:
        lat, lon = (float(render(node["config"][k], v)) for k in ("lat", "lon"))
    except ValueError:
        return "next"
    out.append(action("sendLocation", f"[موقعیت] {lat}, {lon}", latitude=lat, longitude=lon))
    return "next"

def edit(node, v, out):
    text = render(node["config"]["text"], v)[:4096]
    out.append(action("editMessageText", "[ویرایش] " + text, True, text=text))
    return "next"

def delete(node, v, out):
    out.append(action("deleteMessage", "[حذف پیام]", True))
    return "next"

def pin(node, v, out):
    out.append(action("pinChatMessage", "[سنجاق پیام]", True))
    return "next"

def admin(node, v, out):
    text = render(node["config"]["text"], v)[:4096]
    out.append(action("sendMessage", "[به مدیر] " + text, chat_id=node["config"]["chat"].strip(), text=text))
    return "next"

def keyboard(node, v, out):
    m = message(node["config"], v)
    rows = [[{"text": b}] for b in m["buttons"]]
    item = action("sendMessage", m["text"], text=m["text"], reply_markup={"keyboard": rows, "resize_keyboard": True})
    out.append({**item, "reply_markup": item["params"]["reply_markup"]})
    return "next"

def switch(node, v, out):
    c = node["config"]
    left = render(c["left"], v)
    return next((i for i in "123" if c.get("case" + i) and render(c["case" + i], v) == left), "else")

def math(node, v, out):
    c = node["config"]
    try:
        a, b = float(v.get(c["name"]) or 0), float(render(c["value"], v))
        op = c.get("mathop", "+")
        r = a + b if op == "+" else a - b if op == "-" else a * b if op == "*" else a / b
        v[c["name"]] = str(int(r) if r.is_integer() else r)
    except (ValueError, ZeroDivisionError, OverflowError):
        pass
    return "next"

EXECUTORS = {"video": media, "document": media, "audio": media, "location": location, "edit": edit,
             "delete": delete, "pin": pin, "admin": admin, "keyboard": keyboard, "switch": switch,
             "math": math, "stop": lambda node, v, out: None, "send": send, "photo": photo, "ask": ask, "set": set_, "if": if_}

def fields(text, v):
    """خط‌به‌خط name=value؛ اول جدا می‌شود بعد متغیرها جایگزین می‌شوند."""
    pairs = (line.split("=", 1) for line in str(text).splitlines() if "=" in line)
    return {k.strip()[:40]: render(val.strip(), v)[:1000] for k, val in pairs if k.strip()}

def record(node, v, out, data):
    kind, c = node["type"], node["config"]
    table = c["table"].strip()
    if kind == "rec_add":
        data.add(table, fields(c["fields"], v))
        return "next"
    field, mine = c.get("field", "").strip(), c.get("scope", "mine") != "all"
    rows = data.find(table, field, render(c.get("value", ""), v), mine)
    v["count"] = str(len(rows))
    if not rows:
        return "missing"
    if kind == "rec_find":
        v.update({"r_" + k: val for k, val in rows[0]["data"].items()})
        v["list"] = "\n".join("، ".join(r["data"].values()) for r in rows[:10])
    for r in rows:
        if kind == "rec_update":
            data.update(r, fields(c["fields"], v))
        elif kind == "rec_delete":
            data.delete(r["_id"])
    return "found"

DATA_NODES = {"rec_add", "rec_find", "rec_update", "rec_delete"}

def public_https(url):
    """فقط https به آدرس‌های عمومی (جلوگیری از دسترسی به شبکهٔ داخلی)."""
    u = urlsplit(url)
    if u.scheme != "https" or not u.hostname:
        return False
    try:
        return all(ipaddress.ip_address(a[4][0]).is_global for a in socket.getaddrinfo(u.hostname, u.port or 443))
    except (OSError, ValueError):
        return False

def http(node, v, out):
    c = node["config"]
    url = re.sub(r"\{(\w+)\}", lambda m: quote(str(v.get(m[1], "")), safe=""), c["url"])
    if not public_https(url):
        return "error"
    try:
        with requests.request(c.get("method", "GET"), url, data=render(c.get("body", ""), v).encode() or None,
                              headers={"Content-Type": "application/json"}, timeout=5,
                              allow_redirects=False, stream=True) as r:
            raw = next(r.iter_content(100_000), b"").decode("utf-8", "replace")
            status = r.status_code
    except requests.RequestException:
        return "error"
    v["http"] = raw[:3000]
    try:
        v.update({"j_" + k: str(x)[:1000] for k, x in json.loads(raw).items()})
    except (ValueError, AttributeError):
        pass
    return "ok" if 200 <= status < 300 else "error"

EXECUTORS["http"] = http

def delay(node, v, out):
    try:
        sec = min(max(int(float(render(node["config"]["seconds"], v))), 1), 604800)
    except (ValueError, OverflowError):
        return "next"
    out.append({"delay": sec, "resume": node["id"], "text": f"[مکث {sec} ثانیه]", "buttons": []})

def loop(node, v, out):
    key = "_loop_" + node["id"]
    try:
        times = min(int(node["config"]["times"]), 20)
    except ValueError:
        times = 0
    i = int(v.get(key, 0))
    if i >= times:
        v.pop(key, None)
        return "done"
    v[key], v["i"] = i + 1, str(i + 1)
    return "each"

def isadmin(node, v, out):
    return "true" if str(v.get("user_id")) in node["config"]["ids"].replace(",", " ").split() else "false"

def now(node, v, out):
    t = datetime.now(timezone(timedelta(hours=3, minutes=30)))
    v[node["config"]["name"]] = t.strftime("%Y-%m-%d %H:%M")
    return "next"

def copy(node, v, out):
    out.append({**action("copyMessage", "[کپی پیام]", chat_id=render(node["config"]["chat"], v)), "copy": True})
    return "next"

def broadcast(node, v, out):
    if isadmin(node, v, out) == "true":
        text = render(node["config"]["text"], v)[:4096]
        out.append({"broadcast": text, "text": "[همگانی] " + text, "buttons": []})
    return "next"

EXECUTORS.update(delay=delay, loop=loop, isadmin=isadmin, now=now, copy=copy, broadcast=broadcast)
