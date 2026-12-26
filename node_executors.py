"""One executor per action node: returns the next port, or None to pause the branch."""
import re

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
    ok = b in a if c.get("op") == "contains" else (a != b if c.get("op") == "!=" else a == b)
    return "true" if ok else "false"

EXECUTORS = {"send": send, "photo": photo, "ask": ask, "set": set_, "if": if_}
