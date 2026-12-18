"""Stotle self-test: chat, thinking, tool call round trip. usage: python selftest.py"""
import json, time, urllib.request, uuid
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
B = "http://127.0.0.1:8070"
def call(path, body=None, method=None):
    req = urllib.request.Request(B + path, json.dumps(body).encode() if body is not None else None,
                                 {"Content-Type": "application/json"}, method=method or ("POST" if body is not None else "GET"))
    return json.load(urllib.request.urlopen(req, timeout=600))
def gen(chat, effort):
    a = {"id": uuid.uuid4().hex[:10], "role": "assistant", "content": "", "status": "streaming"}
    chat["messages"].append(a); call(f"/api/chats/{chat['id']}", chat, "PUT")
    jid = call("/api/gen", {"chat_id": chat["id"], "msg_id": a["id"], "effort": effort})["job_id"]
    t0 = time.time(); evs = []
    with urllib.request.urlopen(B + f"/api/gen/{jid}/stream", timeout=600) as r:
        for line in r:
            if line.startswith(b"data: "):
                evs.append(json.loads(line[6:]))
    done = evs[-1]
    a.update(content=done.get("content"), reasoning=done.get("reasoning"), status="done", tool_calls=done.get("tool_calls") or None, stats=done.get("stats"))
    print(f"  events={len(evs)} last={done['t']} {time.time()-t0:.1f}s stats={done.get('stats')}")
    return a
cid = "test" + uuid.uuid4().hex[:8]
chat = {"id": cid, "title": "New chat", "messages": [{"id": "u1", "role": "user", "content": "In two sentences, why is the sky blue?"}]}
print("1. plain answer (think low)"); a = gen(chat, "low"); print("  reasoning chars", len(a["reasoning"] or ""), "| answer:", (a["content"] or "")[:160].replace("\n", " "))
chat["messages"].append({"id": "u2", "role": "user", "content": f"What files are in {ROOT}? Use a tool."})
print("2. tool call"); a = gen(chat, "off"); print("  tool_calls:", json.dumps(a.get("tool_calls"))[:250])
for tc in a.get("tool_calls") or []:
    res = call("/api/tools/run", {"name": tc["function"]["name"], "arguments": tc["function"]["arguments"]})
    print("  ran", tc["function"]["name"], "->", res["output"][:200].replace("\n", " | "))
    chat["messages"].append({"id": uuid.uuid4().hex[:8], "role": "tool", "tool_call_id": tc["id"], "content": res["output"], "status": "done"})
print("3. answer after tool"); a = gen(chat, "off"); print("  answer:", (a["content"] or "")[:200].replace("\n", " "))
time.sleep(4); print("4. title:", call(f"/api/chats/{cid}")["title"])
call(f"/api/chats/{cid}", None, "DELETE")
