"""Pure workflow engine shared by Simulator and Runtime."""
from node_executors import EXECUTORS, DATA_NODES, record
from validate import validate

def matches(node, event):
    c, kind, text = node["config"], event["kind"], event["text"]
    if node["type"] == "callback":
        return kind == "callback" and text == c.get("data", "").strip()
    if node["type"] == "join":
        return kind == "join"
    if kind != "message":
        return False
    if node["type"] == "command":
        word = (text.split() or [""])[0].split("@")[0]
        return word == "/" + c.get("command", "").strip().lstrip("/")
    return node["type"] == "message" and not text.startswith("/")

def run(graph, event, saved, data=None, resume=None, max_steps=200):
    nodes = {n["id"]: n for n in graph["nodes"]}
    links = {}
    for e in graph["edges"]:
        links.setdefault((e["from"], e["port"]), []).append(e["to"])
    v = {**saved, "text": event["text"], "name": event.get("name", "")}
    out, queue = [], None
    waiting = nodes.get(v.get("_wait"))
    if not resume and waiting and waiting["type"] == "ask" and event["kind"] == "message" and not event["text"].startswith("/"):
        c, answer = waiting["config"], event["text"].strip()
        if c.get("kind") == "number":
            try:
                float(answer)
            except ValueError:
                return [{"text": "لطفاً فقط عدد بفرستید.", "buttons": []}], v
        if c.get("kind") in ("file", "contact"):
            answer = event.get(c["kind"], "")
        if not answer:
            return [{"text": "لطفاً پاسخ متنی بفرستید.", "buttons": []}], v
        v[c["name"]] = answer
        v.pop("_wait")
        queue = list(links.get((waiting["id"], "next"), []))
    if resume:
        queue = list(links.get((resume, "next"), []))
    if queue is None:
        if event["text"].startswith("/"):
            v.pop("_wait", None)
        queue = [n["id"] for n in graph["nodes"] if matches(n, event)]
    steps = 0
    while queue and steps < max_steps and len(out) < 20:
        node, steps = nodes[queue.pop(0)], steps + 1
        execute = EXECUTORS.get(node["type"])
        if node["type"] == "call":
            name = node["config"].get("flow")
            subs = [n["id"] for n in nodes.values() if n["type"] == "sub" and n["config"].get("flow") == name]
            queue = subs + links.get((node["id"], "next"), []) + queue
            continue
        if node["type"] in DATA_NODES:
            port = record(node, v, out, data) if data else "next"
        else:
            port = execute(node, v, out) if execute else "next"
        queue = links.get((node["id"], port), []) + queue
    return out, v
