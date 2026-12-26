"""Copilot: فقط گراف معتبر پیشنهاد می‌دهد؛ اعمال آن با تأیید کاربر در رابط است."""
import json, requests
import config
from registry import NODES
from validate import validate

def ask_model(messages):
    r = requests.post(config.AI_BASE_URL.rstrip("/") + "/chat/completions", timeout=60,
                      headers={"Authorization": "Bearer " + config.AI_API_KEY},
                      json={"model": config.AI_MODEL, "messages": messages})
    r.raise_for_status()
    return r.json()["choices"][0]["message"]["content"]

def clean(text, old):
    g = json.loads(text[text.index("{"):text.rindex("}") + 1])
    before = {n["id"]: n for n in old.get("nodes", [])}
    nodes = []
    for i, n in enumerate(g["nodes"][:100]):
        prev = before.get(str(n["id"]), {})
        nodes.append({"id": str(n["id"]), "type": str(n["type"]),
                      "config": {str(k): str(v) for k, v in n.get("config", {}).items()},
                      "x": prev.get("x", 16 + i % 2 * 180), "y": prev.get("y", 24 + i * 90)})
    if len({n["id"] for n in nodes}) != len(nodes):
        raise ValueError("duplicate id")
    edges = [{k: str(e[k]) for k in ("from", "port", "to")} for e in g["edges"]]
    return {"nodes": nodes, "edges": edges}

def propose(prompt, old):
    spec = {k: {"title": v[0], "ports": v[2], "fields": v[3], "required": v[4]} for k, v in NODES.items()}
    messages = [{"role": "system", "content": "You design Telegram bot workflows. Reply with JSON only: "
                 '{"nodes":[{"id","type","config"}],"edges":[{"from","port","to"}]}. Use only these node types: '
                 + json.dumps(spec, ensure_ascii=False) + " Connect a button of send/photo/keyboard directly with port b:<button text>. Keep unchanged nodes and their ids. Variables are written {name}."},
                {"role": "user", "content": "Current: " + json.dumps(old, ensure_ascii=False) + "\nRequest: " + prompt}]
    for _ in range(2):
        reply = ask_model(messages)
        try:
            graph = clean(reply, old)
            errors = validate(graph)
        except (ValueError, KeyError, TypeError, AttributeError) as e:
            errors = [f"invalid JSON: {e}"]
        if not errors:
            a = {n["id"]: n for n in old.get("nodes", [])}
            b = {n["id"]: n for n in graph["nodes"]}
            title = lambda n: NODES.get(n["type"], [n["type"]])[0]
            return {"graph": graph,
                    "added": [title(b[i]) for i in b if i not in a],
                    "removed": [title(a[i]) for i in a if i not in b],
                    "modified": [title(b[i]) for i in b if i in a and (a[i]["type"], a[i]["config"]) != (b[i]["type"], b[i]["config"])],
                    "links": [len(old.get("edges", [])), len(graph["edges"])]}
        messages += [{"role": "assistant", "content": reply}, {"role": "user", "content": "Fix these errors: " + "; ".join(errors)}]
    raise ValueError("مدل طرح معتبری نساخت")
