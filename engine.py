"""Pure workflow engine shared by Simulator and Runtime."""
from node_executors import EXECUTORS, DATA_NODES, record
from validate import validate, labels, BUTTON_NODES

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
    if queue is None and not resume and "|" in event["text"] and event["kind"] == "callback":
        nid, _, i = event["text"].rpartition("|")
        if nid in nodes and i.isdigit() and int(i) < len(labels(nodes[nid])):
            queue = list(links.get((nid, "b:" + labels(nodes[nid])[int(i)]), []))
    board = nodes.get(v.get("_kb"))
    if queue is None and not resume and board and event["kind"] == "message" and event["text"] in labels(board):
        queue = list(links.get((board["id"], "b:" + event["text"]), [])) or None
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
        if node["type"] in BUTTON_NODES and out:
            if node["type"] == "keyboard":
                v["_kb"] = node["id"]
            else:
                out[-1]["data"] = [f"{node['id']}|{i}" if (node["id"], "b:" + b) in links else b
                                   for i, b in enumerate(out[-1]["buttons"])]
        queue = links.get((node["id"], port), []) + queue
    return out, v
