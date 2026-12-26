from registry import NODES, TRIGGERS

BUTTON_NODES = {"send", "photo", "keyboard"}

def labels(node):
    return [b.strip() for b in str(node["config"].get("buttons", "")).split(",") if b.strip()]

def validate(graph):
    errors, nodes = [], {}
    for n in graph.get("nodes", []):
        t, c = n.get("type"), n.get("config")
        if t not in NODES or not isinstance(c, dict) or not n.get("id"):
            errors.append(f"بلوک نامعتبر: {t}")
            continue
        nodes[n["id"]] = n
        errors += [f"{NODES[t][0]}: فیلد {f} خالی است" for f in NODES[t][4] if not str(c.get(f, "")).strip()]
        if any(len(b.strip().encode()) > 64 for b in str(c.get("buttons", "")).split(",")):
            errors.append("متن هر دکمه حداکثر ۶۴ بایت است")
    for e in graph.get("edges", []):
        a, b = nodes.get(e.get("from")), nodes.get(e.get("to"))
        if not a or not b or (e.get("port") not in NODES[a["type"]][2] and not (a["type"] in BUTTON_NODES and e.get("port") in ["b:" + x for x in labels(a)])) or b["type"] in TRIGGERS:
            errors.append("اتصال نامعتبر")
    if not any(n["type"] in TRIGGERS for n in nodes.values()):
        errors.append("حداقل یک بلوک شروع لازم است")
    return errors
