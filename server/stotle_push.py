"""Push notifications for Stotle: a pop-up on the PC or phone when a task finishes or needs the user's OK.

Standard Web Push: each browser or installed app that turns notifications on gives Stotle a subscription; Stotle
sends it a short message through that browser's push service (Google, Mozilla, Apple, Microsoft), which wakes the
device even when Stotle's page is closed. The message is encrypted end to end for that browser, so the push service
cannot read it. Nothing is sent when the user is looking at Stotle anyway.
"""
from __future__ import annotations

import asyncio
import base64
import json
import threading
import time
from pathlib import Path

DATA = Path(".")
LOG = print
LOCK = threading.Lock()
LAST_SEEN = 0.0                 # when a Stotle page was last visible and focused, on any device
CONTACT = "mailto:stotle-push@example.com"   # the push services ask for a contact; nothing personal goes here


def init(data: Path, log=print):
    global DATA, LOG
    DATA, LOG = data, log


def _subs_path() -> Path:
    return DATA / "push_subscriptions.json"


def _key_path() -> Path:
    return DATA / "push_key.pem"


def _subs() -> list[dict]:
    try:
        return json.loads(_subs_path().read_text(encoding="utf-8"))
    except Exception:
        return []


def _save(subs: list[dict]):
    _subs_path().write_text(json.dumps(subs, indent=1), encoding="utf-8")


def _vapid():
    from py_vapid import Vapid01
    p = _key_path()
    if p.exists():
        return Vapid01.from_file(str(p))
    v = Vapid01()
    v.generate_keys()
    v.save_key(str(p))
    return v


def public_key() -> str:
    """The key a browser needs to subscribe (made on first use and kept in the data folder)."""
    from cryptography.hazmat.primitives import serialization
    with LOCK:
        raw = _vapid().public_key.public_bytes(serialization.Encoding.X962, serialization.PublicFormat.UncompressedPoint)
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode()


def subscribe(sub: dict) -> int:
    if not (isinstance(sub, dict) and str(sub.get("endpoint") or "").startswith("https://") and (sub.get("keys") or {}).get("p256dh")):
        raise ValueError("not a push subscription")
    with LOCK:
        subs = [s for s in _subs() if s.get("endpoint") != sub["endpoint"]]
        subs.append({"endpoint": sub["endpoint"], "keys": sub["keys"], "added": time.time()})
        _save(subs[-20:])
        return len(subs)


def unsubscribe(endpoint: str):
    with LOCK:
        _save([s for s in _subs() if s.get("endpoint") != endpoint])


def seen():
    global LAST_SEEN
    LAST_SEEN = time.time()


def _send(payload: dict) -> int:
    from pywebpush import WebPushException, webpush
    sent, dead = 0, []
    for s in _subs():
        try:
            webpush(subscription_info={"endpoint": s["endpoint"], "keys": s["keys"]}, data=json.dumps(payload),
                    vapid_private_key=str(_key_path()), vapid_claims={"sub": CONTACT}, ttl=3600, timeout=10)
            sent += 1
        except WebPushException as exc:
            code = getattr(getattr(exc, "response", None), "status_code", 0)
            if code in (404, 410):          # the browser dropped this subscription
                dead.append(s["endpoint"])
                LOG(f"[push] a device's subscription has ended ({code}); it re-subscribes when Stotle is next opened there")
            else:
                LOG(f"[push] failed ({code}): {str(exc)[:160]}")
        except Exception as exc:
            LOG(f"[push] failed: {type(exc).__name__}: {str(exc)[:160]}")
    if dead:
        with LOCK:
            _save([s for s in _subs() if s.get("endpoint") not in dead])
    return sent


async def notify(title: str, body: str = "", cid: str = "", tag: str = "", force: bool = False) -> int:
    """Send a pop-up to every subscribed device, unless the user is looking at Stotle right now. Returns how many went out."""
    try:
        if not _subs() or (not force and time.time() - LAST_SEEN < 12):
            return 0
        _vapid()
        n = await asyncio.to_thread(_send, {"title": title[:80], "body": body[:180], "cid": cid, "tag": tag or cid or "stotle"})
        LOG(f"[push] “{title[:40]}” -> {n} device(s)")
        return n
    except Exception as exc:
        LOG(f"[push] error: {type(exc).__name__}: {exc}")
        return 0
