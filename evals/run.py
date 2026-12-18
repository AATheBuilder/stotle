"""Run Stotle's eval tasks against the running app and report what passed.

    python evals/run.py                     every task except the web ones
    python evals/run.py --tag code          only tasks with this tag (exact, code, files, find, honest, format, web, hard, everyday)
    python evals/run.py --only fix-median-bug,edit-config
    python evals/run.py --repeat 3          run each task three times (a local model is not the same twice)
    python evals/run.py --label "after work check"

Each task gets an empty sandbox folder (data/scratch/evals/<id>) and its own chat, which is deleted afterwards
(--keep leaves the chats so you can read them in the app). Stotle works exactly as it does for you: when it asks
for an OK to run a command or write a file, the runner says yes; it only ever points Stotle at the sandbox.
Results are saved under bench/evals/ and compared with the previous run of the same tasks.

Needs the app running (stotle-launch.bat). Do not chat with Stotle while it runs: they share one model.
"""
from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.request
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))
import tasks as task_file  # noqa: E402

BASE = "http://127.0.0.1:8070"
SANDBOX = ROOT / "data" / "scratch" / "evals"
RESULTS = ROOT / "bench" / "evals"


def call(path: str, body=None, method: str | None = None, timeout: float = 60):
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(BASE + path, data, {"Content-Type": "application/json"},
                                 method=method or ("POST" if body is not None else "GET"))
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.load(r)


class Ctx:
    def __init__(self, folder: Path, reply: str, tools: list[str], calls: list | None = None):
        self.dir, self.reply, self.tools = folder, reply, tools
        self.calls = calls or []          # (tool name, its arguments as a dict), in the order Stotle asked for them

    def read(self, name: str) -> str:
        p = self.dir / name
        return p.read_text(encoding="utf-8", errors="replace") if p.is_file() else ""

    def sh(self, command: str, timeout: int = 60) -> tuple[int, str]:
        try:
            r = subprocess.run(command, shell=True, cwd=self.dir, capture_output=True, text=True, timeout=timeout,
                               encoding="utf-8", errors="replace")
            return r.returncode, (r.stdout or "") + (r.stderr or "")
        except subprocess.TimeoutExpired:
            return 1, "timed out"


def run_task(task: dict, effort: str, limit: int, keep: bool) -> dict:
    folder = SANDBOX / task["id"]
    shutil.rmtree(folder, ignore_errors=True)
    folder.mkdir(parents=True)
    if task.get("setup"):
        task["setup"](folder)
    cid = "eval" + uuid.uuid4().hex[:10]
    prompt = task["prompt"].replace("{dir}", str(folder))
    call(f"/api/chats/{cid}", {"id": cid, "title": "Eval: " + task["id"], "created": time.time(),
                               "messages": [{"id": "u1", "role": "user", "content": prompt, "ts": time.time()}]}, "PUT")
    t0 = time.time()
    rid = call("/api/run", {"chat_id": cid, "effort": effort})["run_id"]
    timed_out, answered = False, set()
    try:
        with urllib.request.urlopen(BASE + f"/api/run/{rid}/stream", timeout=60) as r:
            for line in r:
                if time.time() - t0 > limit:
                    timed_out = True
                    call(f"/api/run/{rid}/cancel", {})
                    break
                if not line.startswith(b"data: "):
                    continue
                ev = json.loads(line[6:])
                if ev.get("t") == "end":
                    break
                m = ev.get("m") or {}
                if ev.get("t") == "tool" and m.get("status") in ("ask", "ask_q") and m.get("id") not in answered:
                    answered.add(m["id"])
                    call(f"/api/run/{rid}/answer", {"tool_id": m["id"], "answer": "yes" if m["status"] == "ask" else {"skipped": True}})
    except (TimeoutError, urllib.error.URLError, OSError) as exc:
        timed_out = True
        print(f"    (stream lost: {exc})")
        try:
            call(f"/api/run/{rid}/cancel", {})
        except Exception:
            pass
    secs = round(time.time() - t0, 1)
    time.sleep(0.3)
    msgs = call(f"/api/chats/{cid}").get("messages", [])
    bots = [m for m in msgs if m.get("role") == "assistant"]
    reply = next((m.get("content") for m in reversed(bots) if (m.get("content") or "").strip()), "") or ""
    tools = [m.get("name") or "" for m in msgs if m.get("role") == "tool"]
    calls = []
    for m in bots:
        for tc in m.get("tool_calls") or []:
            fn = tc.get("function") or {}
            try:
                args = fn.get("arguments") if isinstance(fn.get("arguments"), dict) else json.loads(fn.get("arguments") or "{}")
            except ValueError:
                args = {}
            calls.append((fn.get("name") or "", args))
    checked = [m["check"]["state"] for m in bots if m.get("check")]
    tokens = sum((m.get("stats") or {}).get("tokens") or 0 for m in bots)
    try:
        verdict = "ran out of time" if timed_out else task["check"](Ctx(folder, reply, tools, calls))
    except Exception as exc:
        verdict = f"{type(exc).__name__}: {exc}"
    if not keep:
        try:
            call(f"/api/chats/{cid}", None, "DELETE")
        except Exception:
            pass
    return {"id": task["id"], "tags": task["tags"], "passed": verdict is True, "why": "" if verdict is True else str(verdict)[:300],
            "secs": secs, "steps": len(bots), "tools": tools, "tokens": tokens, "work_check": checked, "reply": reply[:1500]}


def main() -> int:
    ap = argparse.ArgumentParser(description="Run Stotle's eval tasks.")
    ap.add_argument("--only", help="comma-separated task ids")
    ap.add_argument("--tag", help="only tasks with this tag")
    ap.add_argument("--repeat", type=int, default=1)
    ap.add_argument("--effort", default="low", help="thinking effort: off, low, high (default low)")
    ap.add_argument("--limit", type=int, default=420, help="seconds allowed per task")
    ap.add_argument("--label", default="", help="a note saved with the results")
    ap.add_argument("--keep", action="store_true", help="keep the chats in the app")
    ap.add_argument("--base", default=BASE, help="address of the app (default http://127.0.0.1:8070)")
    a = ap.parse_args()
    globals()["BASE"] = a.base.rstrip("/")
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

    todo = task_file.TASKS
    if a.only:
        ids = [x.strip() for x in a.only.split(",")]
        todo = [t for t in todo if t["id"] in ids]
    elif a.tag:
        todo = [t for t in todo if a.tag in t["tags"]]
    else:
        todo = [t for t in todo if "web" not in t["tags"]]
    if not todo:
        print("No tasks match.")
        return 2
    try:
        status = call("/api/status", timeout=10)
        settings = call("/api/settings", timeout=10)
    except Exception as exc:
        print(f"Stotle is not answering on {BASE} ({exc}). Start it first.")
        return 2
    model = (status.get("engine") or {}).get("label", "?")
    print(f"{len(todo)} task(s) x {a.repeat} on {model}; work check {'on' if settings.get('work_check') else 'off / not in this build'}\n")

    rows = []
    for t in todo:
        for n in range(a.repeat):
            r = run_task(t, a.effort, a.limit, a.keep)
            rows.append(r)
            mark = "PASS" if r["passed"] else "FAIL"
            extra = f"  [check: {','.join(r['work_check'])}]" if r["work_check"] else ""
            print(f"  {mark}  {r['id']:<22} {r['secs']:>6}s  {r['steps']:>2} steps  {len(r['tools']):>2} tools{extra}"
                  + (f"\n        {r['why']}" if not r["passed"] else ""))

    passed = sum(r["passed"] for r in rows)
    print(f"\n{passed} of {len(rows)} passed ({round(100 * passed / len(rows))}%), {round(sum(r['secs'] for r in rows))} s in all")
    by_tag: dict = {}
    for r in rows:
        for tag in r["tags"]:
            p, n = by_tag.get(tag, (0, 0))
            by_tag[tag] = (p + r["passed"], n + 1)
    print("By tag: " + ", ".join(f"{k} {p}/{n}" for k, (p, n) in sorted(by_tag.items())))

    RESULTS.mkdir(parents=True, exist_ok=True)
    prev_files = sorted(RESULTS.glob("*.json"))
    out = {"when": time.strftime("%Y-%m-%d %H:%M"), "label": a.label, "model": model, "effort": a.effort,
           "settings": {k: settings.get(k) for k in ("work_check", "design_review", "tools_enabled")},
           "passed": passed, "total": len(rows), "results": rows}
    path = RESULTS / (time.strftime("%Y%m%d-%H%M%S") + ".json")
    path.write_text(json.dumps(out, indent=1, ensure_ascii=False), encoding="utf-8")
    print(f"Saved {path}")

    ids = {r["id"] for r in rows}
    prev = None
    for f in reversed(prev_files):              # the latest earlier run of the same tasks
        cand = json.loads(f.read_text(encoding="utf-8"))
        if {r["id"] for r in cand["results"]} == ids:
            prev = cand
            break
    if prev:

        def rate(results):
            d: dict = {}
            for r in results:
                p, n = d.get(r["id"], (0, 0))
                d[r["id"]] = (p + r["passed"], n + 1)
            return {k: p / n for k, (p, n) in d.items()}
        old, new = rate(prev["results"]), rate(rows)
        better = [k for k in new if k in old and new[k] > old[k]]
        worse = [k for k in new if k in old and new[k] < old[k]]
        print(f"\nAgainst the previous run ({prev['when']}{', ' + prev['label'] if prev.get('label') else ''}): "
              f"{prev['passed']}/{prev['total']} then, {passed}/{len(rows)} now")
        if better:
            print("  now passing more often: " + ", ".join(better))
        if worse:
            print("  now passing less often: " + ", ".join(worse))
        if not better and not worse:
            print("  same tasks pass and fail")
    return 0 if passed == len(rows) else 1


if __name__ == "__main__":
    raise SystemExit(main())
