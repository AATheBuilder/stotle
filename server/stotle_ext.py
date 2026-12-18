"""Extra tools for Stotle: a browser it drives (its own Chrome profile, none of the user's logins),
screen capture, and Word / Excel control through their own automation (COM).

Safety rules built in (not left to the model):
- the browser never types into password, card, bank or ID fields, and hands human-verification (CAPTCHA) steps to the user;
- it refuses to press buttons that complete a payment (the user finishes those);
- buttons that send or submit something always need the user's OK, showing the form contents.
"""
from __future__ import annotations

import asyncio
import json
import os
import re
import subprocess
import time
import urllib.parse
import uuid
from pathlib import Path

import aiohttp

NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)

# ------------------------------------------------------------------------------------------
# Browser (Chrome DevTools Protocol, no extra packages)
# ------------------------------------------------------------------------------------------
SENSITIVE_FIELD = re.compile(
    r"pass(word|code|phrase)?\b|passwd|\bpin\b|one.?time|otp\b|2fa|verification.?code|security.?code|"
    r"card|cvv|cvc|csc|expir|iban|swift|bic\b|sort.?code|routing|account.?(no|num)|bank|"
    r"ssn|social.?security|passport|national.?id|tax.?id|driver.?s?.?licen[cs]e", re.I)
SENSITIVE_AUTOCOMPLETE = re.compile(r"password|cc-|one-time-code|transaction", re.I)
PAY_WORDS = re.compile(r"\b(pay( now)?|place (your )?order|buy now|complete (purchase|order|payment)|confirm (payment|purchase|order)|"
                       r"checkout|check out|purchase|subscribe now|donate)\b", re.I)
SUBMIT_WORDS = re.compile(r"\b(submit|send|post|publish|apply|register|sign ?up|create account|book|reserve|confirm|"
                          r"save|delete|remove|unsubscribe|accept|agree|continue|next|finish|done|upload|share|reply|comment)\b", re.I)
CAPTCHA = re.compile(r"captcha|not a robot|recaptcha|hcaptcha|turnstile|verify you are human", re.I)

# helpers kept on the page: a registry of numbered elements (also inside shadow roots and same-origin frames),
# their centre in page coordinates, and a hit test that looks through shadow roots and frames
HELPERS_JS = r"""
(() => {
  if (window.__stotleHelpers) return true;
  window.__stotleHelpers = 1;
  window.__stotleEls = window.__stotleEls || new Map();
  window.__stotleGet = (r) => { r = String(r); const e = window.__stotleEls.get(r); if (e && e.isConnected) return e;
    return document.querySelector('[data-stotle-ref="' + r + '"]'); };
  window.__stotleOff = (el) => { let x = 0, y = 0, w = el.ownerDocument.defaultView;
    while (w && w !== window) { const f = w.frameElement; if (!f) break; const r = f.getBoundingClientRect();
      x += r.x + f.clientLeft; y += r.y + f.clientTop; w = w.parent; } return [x, y]; };
  window.__stotleBox = (r) => { const e = __stotleGet(r); if (!e) return null; const b = e.getBoundingClientRect(), o = __stotleOff(e);
    return [o[0] + b.x + b.width / 2, o[1] + b.y + b.height / 2]; };
  window.__stotleAt = (x, y) => { let d = document, e = null, ox = 0, oy = 0;
    for (let i = 0; i < 8; i++) {
      const n = d.elementFromPoint(x - ox, y - oy); if (!n) break; e = n;
      let s = n; while (s && s.shadowRoot) { const m = s.shadowRoot.elementFromPoint(x - ox, y - oy); if (!m || m === s) break; e = m; s = m; }
      if (e.tagName === 'IFRAME' || e.tagName === 'FRAME') { try { const cd = e.contentDocument; if (!cd) break; const r = e.getBoundingClientRect();
        ox += r.x + e.clientLeft; oy += r.y + e.clientTop; d = cd; continue; } catch (_) { break; } }
      break; }
    return e; };
  window.__stotleHit = (r, x, y) => { const t = __stotleGet(r), e = __stotleAt(x, y); return !!(t && e && (t === e || t.contains(e) || e.contains(t))); };
  window.__stotleRef = (el) => { if (!el) return null; for (const [k, v] of window.__stotleEls) if (v === el) return k;
    const k = String(++window.__stotleN || (window.__stotleN = 1)); window.__stotleEls.set(k, el); try { el.dataset.stotleRef = k; } catch (_) {} return k; };
  return true;
})()
"""

SNAPSHOT_JS = r"""
(() => {
  const VW = innerWidth, VH = innerHeight;
  const vis = (el) => { const r = el.getBoundingClientRect(); const s = getComputedStyle(el);
    return r.width > 1 && r.height > 1 && s.visibility !== 'hidden' && s.display !== 'none' && s.opacity !== '0'; };
  const sel = 'a[href],button,input:not([type=hidden]),select,textarea,[role=button],[role=link],[role=checkbox],[role=radio],[role=tab],[role=menuitem],[role=option],[role=switch],[role=combobox],[contenteditable=true],summary,[onclick],[tabindex]:not([tabindex="-1"])';
  // every document and shadow root on the page, with its offset from the top window
  const roots = [];
  const walk = (root, ox, oy, depth) => {
    roots.push([root, ox, oy]); if (depth > 4) return;
    for (const el of root.querySelectorAll('*')) {
      if (el.shadowRoot) walk(el.shadowRoot, ox, oy, depth + 1);
      if (el.tagName === 'IFRAME' || el.tagName === 'FRAME') { try { const d = el.contentDocument; if (d && d.body) { const r = el.getBoundingClientRect();
        walk(d, ox + r.x + el.clientLeft, oy + r.y + el.clientTop, depth + 1); } } catch (_) {} }
    }
  };
  walk(document, 0, 0, 0);
  const seen = new Set(), items = [];
  const add = (el, ox, oy) => {
    if (seen.has(el) || !vis(el)) return; seen.add(el);
    const b = el.getBoundingClientRect(), x = b.x + ox, y = b.y + oy;
    const inView = x + b.width > 0 && y + b.height > 0 && x < VW && y < VH;
    const ref = __stotleRef(el);
    const tag = el.tagName.toLowerCase(); const type = (el.getAttribute('type') || '').toLowerCase();
    const label = (el.labels && el.labels[0] && el.labels[0].innerText) || el.getAttribute('aria-label') || el.getAttribute('placeholder') || el.getAttribute('title') || el.getAttribute('alt') || el.getAttribute('name') || '';
    const text = (el.innerText || el.value || '').replace(/\s+/g, ' ').trim().slice(0, 80);
    const role = el.getAttribute('role');
    let d = `[${ref}] ` + (tag === 'a' ? 'link' : tag === 'input' ? `input type=${type || 'text'}` : role || tag);
    if (label) d += ` "${label.replace(/\s+/g, ' ').trim().slice(0, 60)}"`;
    if (text && tag !== 'input' && tag !== 'textarea' && tag !== 'select') d += ` ${JSON.stringify(text)}`;
    if (!label && !text) { const hint = ((el.id || '') + ' ' + (typeof el.className === 'string' ? el.className : '')).replace(/\s+/g, ' ').trim().slice(0, 50);
      d += hint ? ` (no text; looks like: ${hint})` : ' (no text: see the screenshot)'; }
    if (tag === 'input' || tag === 'textarea') { if (type === 'checkbox' || type === 'radio') d += el.checked ? ' (checked)' : ' (not checked)';
      else if (type !== 'password' && el.value) d += ` value=${JSON.stringify(el.value.slice(0, 60))}`; }
    if (tag === 'select') d += ' options: ' + [...el.options].slice(0, 25).map(o => (o.selected ? '*' : '') + o.text.trim()).join(' | ');
    if (el.disabled) d += ' (disabled)';
    if (el.ownerDocument !== document) d += ' (in a frame)';
    if (!inView) d += ' (off screen)';
    items.push([inView ? 0 : 1, d]);
  };
  for (const [root, ox, oy] of roots) {
    for (const el of root.querySelectorAll(sel)) add(el, ox, oy);
    // clickable things that are not buttons or links: the top element of a pointer-cursor area with nothing clickable inside
    let k = 0;
    for (const el of root.querySelectorAll('div,span,li,img,svg,i,td,label,p,canvas,h1,h2,h3,h4,figure')) {
      if (++k > 4000) break;
      if (seen.has(el) || el.closest(sel)) continue;
      const cs = getComputedStyle(el); if (cs.cursor !== 'pointer') continue;
      const p = el.parentElement; if (p && getComputedStyle(p).cursor === 'pointer') continue;
      if (el.querySelector(sel)) continue;
      add(el, ox, oy);
    }
  }
  items.sort((a, b) => a[0] - b[0]);
  const els = items.slice(0, 160).map(i => i[1]);
  let text = (document.body ? document.body.innerText : '').replace(/\n{3,}/g, '\n\n').trim();
  for (const [root] of roots.slice(1)) if (root.nodeType === 9 && root.body) { const t = root.body.innerText.replace(/\n{3,}/g, '\n\n').trim(); if (t) text += '\n\n[in a frame]\n' + t; }
  return JSON.stringify({title: document.title, url: location.href, text: text.slice(0, 12000), more: text.length > 12000, els, hidden: Math.max(0, items.length - 160),
    focus: ((e) => (e && (e.isContentEditable || ['INPUT', 'TEXTAREA', 'SELECT'].includes(e.tagName))) ? ((e.dataset || {}).stotleRef || e.tagName.toLowerCase()) : '')(document.activeElement),
    sy: Math.round(scrollY), sh: Math.max(document.documentElement.scrollHeight, document.body ? document.body.scrollHeight : 0), vh: VH});
})()
"""

# when the page last changed (text or structure), so Stotle can wait until it has stopped changing rather than a fixed time
QUIET_JS = r"""
(() => {
  if (!window.__stotleMutObs) {
    window.__stotleMut = performance.now();
    // Stotle's own click ring and number boxes are not the page changing
    const own = (n) => n.nodeType === 1 && (n.id === '__stotleMarks' || (n.dataset && n.dataset.stotleUi));
    try { window.__stotleMutObs = new MutationObserver((recs) => {
        for (const r of recs) { if (r.type === 'childList' && [...r.addedNodes, ...r.removedNodes].every(own)) continue;
          window.__stotleMut = performance.now(); return; } });
      window.__stotleMutObs.observe(document.documentElement, {subtree: true, childList: true, characterData: true}); } catch (_) {}
  }
  return [document.readyState, performance.now() - window.__stotleMut];
})()
"""

# what is under a point, for the note after click_at: the button, link or field there (or that there is none)
HIT_JS = r"""
((x, y) => {
  const e = __stotleAt(x, y); if (!e) return null;
  const sel = 'a[href],button,input,select,textarea,label,[role=button],[role=link],[role=checkbox],[role=radio],[role=tab],[role=menuitem],[role=option],[role=switch],[role=combobox],[contenteditable=true],summary,[onclick]';
  const c = e.closest(sel); let ptr = false; try { ptr = getComputedStyle(e).cursor === 'pointer'; } catch (_) {}
  const t = c || e, tag = t.tagName.toLowerCase(), type = (t.getAttribute('type') || '').toLowerCase();
  const lab = (t.labels && t.labels[0] && t.labels[0].innerText) || '';
  const name = (t.getAttribute('aria-label') || lab || (t.innerText || '').replace(/\s+/g, ' ').trim() || t.getAttribute('title') || t.getAttribute('placeholder') || t.getAttribute('alt') || t.getAttribute('name') || '').replace(/\s+/g, ' ').trim().slice(0, 60);
  return {ref: (c || ptr) ? __stotleRef(t) : null, tag, type, role: t.getAttribute('role') || '', name, clickable: !!c || ptr,
    picture: ['canvas', 'svg', 'img', 'video', 'path'].includes(e.tagName.toLowerCase())};
})
"""

# the text showing in the window right now (the page's full text is long; after a scroll only this part matters)
VIEW_TEXT_JS = r"""
(() => {
  if (!document.body) return '';
  const w = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT), r = document.createRange();
  const out = []; let node, last = null, n = 0, k = 0;
  while ((node = w.nextNode()) && n < 5000 && ++k < 20000) {
    const t = node.nodeValue.replace(/\s+/g, ' ').trim(); if (!t) continue;
    const p = node.parentElement; if (!p || ['SCRIPT', 'STYLE', 'NOSCRIPT', 'TEMPLATE'].includes(p.tagName)) continue;
    r.selectNodeContents(node); const b = r.getBoundingClientRect();
    if (b.width < 1 || b.height < 1 || b.bottom < 0 || b.top > innerHeight || b.right < 0 || b.left > innerWidth) continue;
    const cs = getComputedStyle(p); if (cs.visibility === 'hidden' || cs.display === 'none' || cs.opacity === '0') continue;
    const blk = p.closest('p,li,td,th,h1,h2,h3,h4,h5,h6,div,section,article,tr,pre,blockquote,button,label');
    out.push((out.length ? (blk !== last ? '\n' : ' ') : '') + t); last = blk; n += t.length;
  }
  return out.join('').trim();
})()
"""

# numbered boxes drawn over the page for a screenshot, matching the refs (removed right after)
MARKS_JS = r"""
(() => {
  const box = document.createElement('div'); box.id = '__stotleMarks';
  box.style.cssText = 'position:fixed;inset:0;pointer-events:none;z-index:2147483647';
  let k = 0;
  for (const [r, e] of window.__stotleEls || []) {
    if (!e.isConnected) continue;
    const b = e.getBoundingClientRect(), o = __stotleOff(e), x = b.x + o[0], y = b.y + o[1];
    if (b.width < 2 || b.height < 2 || x + b.width < 0 || y + b.height < 0 || x > innerWidth || y > innerHeight) continue;
    const f = document.createElement('div');
    f.style.cssText = `position:absolute;left:${x}px;top:${y}px;width:${b.width}px;height:${b.height}px;outline:1.5px solid rgba(255,0,110,.8);border-radius:2px`;
    const t = document.createElement('span'); t.textContent = r;
    t.style.cssText = 'position:absolute;left:-1px;top:-1px;transform:translateY(-100%);background:#ff006e;color:#fff;font:bold 11px/13px Arial,sans-serif;padding:0 3px;border-radius:3px;white-space:nowrap';
    if (y < 14) t.style.transform = 'none';
    f.appendChild(t); box.appendChild(f); if (++k >= 150) break;
  }
  document.documentElement.appendChild(box); return k;
})()
"""

DESCRIBE_JS = r"""
((ref) => {
  const el = window.__stotleGet ? window.__stotleGet(ref) : document.querySelector(`[data-stotle-ref="${ref}"]`);
  if (!el) return JSON.stringify({missing: true});
  const attr = (k) => el.getAttribute(k) || '';
  const lab = (el.labels && el.labels[0] && el.labels[0].innerText) || '';
  const form = el.form || el.closest('form');
  const fields = [];
  if (form) for (const f of form.elements) {
    if (!f.name && !f.id) continue; const t = (f.type || '').toLowerCase();
    if (['hidden', 'submit', 'button', 'reset'].includes(t)) continue;
    const name = (f.labels && f.labels[0] && f.labels[0].innerText.trim()) || f.getAttribute('aria-label') || f.placeholder || f.name || f.id;
    let v = t === 'password' ? (f.value ? '(hidden)' : '') : (t === 'checkbox' || t === 'radio') ? (f.checked ? 'checked' : '') : (f.tagName === 'SELECT' ? (f.selectedOptions[0] || {}).text : f.value);
    if (v) fields.push(`${String(name).slice(0, 50)}: ${String(v).slice(0, 120)}`);
  }
  return JSON.stringify({tag: el.tagName.toLowerCase(), type: (attr('type') || '').toLowerCase(), text: (el.innerText || el.value || '').trim().slice(0, 120),
    label: lab || attr('aria-label') || attr('placeholder') || attr('title'), name: attr('name'), id: el.id, autocomplete: attr('autocomplete'),
    inForm: !!form, fields, href: attr('href'), frameSrc: ''});
})
"""


class Browser:
    def __init__(self, chrome_paths: list[str], profile: Path, shots: Path, port: int = 9333, log=print):
        self.chrome = next((p for p in chrome_paths if os.path.exists(p)), None)
        self.profile, self.shots, self.port, self.log = profile, shots, port, log
        self.proc: subprocess.Popen | None = None
        self.visible = False
        self.ws = None
        self.session: aiohttp.ClientSession | None = None
        self.target = None
        self.ids = 0
        self.pending: dict[int, asyncio.Future] = {}
        self.reader: asyncio.Task | None = None
        self.dialog: str | None = None
        self.lock = asyncio.Lock()
        self.last: dict | None = None          # the page as the model last read it (to report only what changed)
        self.zoom: tuple | None = None         # (x, y, w, h) in page pixels of the zoomed picture the model is looking at
        self.inflight: dict[str, float] = {}   # network requests still running -> when they started
        self.loading = False                   # the tab is loading a new page
        # live view for the side panel: the latest screencast frame
        self.frame: str | None = None
        self.meta: dict = {}
        self.seq = 0
        self.frame_ev = asyncio.Event()

    @property
    def base(self):
        return f"http://127.0.0.1:{self.port}"

    async def _alive(self) -> bool:
        try:
            async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=2)) as s:
                async with s.get(self.base + "/json/version") as r:
                    return r.status == 200
        except Exception:
            return False

    async def start(self, visible: bool = False):
        if await self._alive() and visible == self.visible:
            return
        await self.stop()
        if not self.chrome:
            raise RuntimeError("Chrome or Edge was not found on this PC")
        self.profile.mkdir(parents=True, exist_ok=True)
        args = [self.chrome, f"--remote-debugging-port={self.port}", "--remote-debugging-address=127.0.0.1",
                f"--user-data-dir={self.profile}", "--no-first-run", "--no-default-browser-check",
                "--disable-features=Translate,MediaRouter", "--window-size=1280,900", "--lang=en-GB", "about:blank"]
        if not visible:
            ver = next(
                (d.name for d in Path(self.chrome).parent.iterdir() if d.is_dir() and re.match(r"^\d+\.\d+\.\d+\.\d+$", d.name)),
                "134.0.0.0",
            )
            ua = f"Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/{ver} Safari/537.36"
            args[1:1] = ["--headless=new", f"--user-agent={ua}"]
        self.proc = subprocess.Popen(args, creationflags=0 if visible else NO_WINDOW,
                                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        self.visible = visible
        for _ in range(60):
            if await self._alive():
                break
            await asyncio.sleep(0.25)
        else:
            raise RuntimeError("the browser did not start")
        self.log(f"[browser] started ({'visible' if visible else 'hidden'})")

    async def stop(self):
        await self._detach()
        try:
            if await self._alive():
                async with aiohttp.ClientSession() as s:
                    async with s.get(self.base + "/json/version") as r:
                        wsurl = (await r.json())["webSocketDebuggerUrl"]
                    async with s.ws_connect(wsurl) as w:
                        await w.send_str(json.dumps({"id": 1, "method": "Browser.close"}))
                        await asyncio.sleep(0.5)
        except Exception:
            pass
        if self.proc and self.proc.poll() is None:
            try:
                self.proc.kill()
            except Exception:
                pass
        self.proc = None

    async def _detach(self):
        if self.reader:
            self.reader.cancel()
        for ob in (self.ws, self.session):
            try:
                if ob:
                    await ob.close()
            except Exception:
                pass
        self.ws = self.session = self.reader = self.target = None

    async def _pages(self) -> list[dict]:
        async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=5)) as s:
            async with s.get(self.base + "/json/list") as r:
                return [t for t in await r.json() if t.get("type") == "page" and not str(t.get("url") or "").startswith("chrome://omnibox")]

    async def _attach(self, target: dict):
        await self._detach()
        self.session = aiohttp.ClientSession()
        self.ws = await self.session.ws_connect(target["webSocketDebuggerUrl"], max_msg_size=64 * 1024 * 1024)
        self.target = target["id"]
        self.reader = asyncio.create_task(self._read())
        self.inflight, self.loading, self.zoom = {}, False, None
        await self.cmd("Page.enable")
        await self.cmd("Runtime.enable")
        try:
            await self.cmd("Network.enable", {}, 5)   # only to know when the page has finished fetching (see settle)
        except Exception:
            pass
        await self._front()
        await self.cmd("Page.startScreencast", {"format": "jpeg", "quality": 60, "maxWidth": 1280, "maxHeight": 1000, "everyNthFrame": 1})

    async def _read(self):
        try:
            async for msg in self.ws:
                if msg.type != aiohttp.WSMsgType.TEXT:
                    continue
                d = json.loads(msg.data)
                if "id" in d and d["id"] in self.pending:
                    fut = self.pending.pop(d["id"])
                    if not fut.done():
                        fut.set_result(d)
                elif d.get("method") == "Page.screencastFrame":
                    p = d["params"]
                    self.frame, self.meta = p["data"], p.get("metadata") or {}
                    self.seq += 1
                    self.frame_ev.set()
                    self.frame_ev = asyncio.Event()
                    asyncio.create_task(self.cmd("Page.screencastFrameAck", {"sessionId": p["sessionId"]}))
                elif d.get("method") == "Network.requestWillBeSent":
                    p = d.get("params") or {}
                    if p.get("type") not in ("WebSocket", "EventSource", "Media", "Ping", "Image", "Font"):
                        self.inflight[p.get("requestId")] = time.time()
                        if len(self.inflight) > 400:
                            self.inflight.clear()
                elif d.get("method") in ("Network.loadingFinished", "Network.loadingFailed"):
                    self.inflight.pop((d.get("params") or {}).get("requestId"), None)
                elif d.get("method") in ("Page.frameStartedLoading", "Page.frameStoppedLoading"):
                    if (d.get("params") or {}).get("frameId") == self.target:   # the tab's own page, not an ad frame
                        self.loading = d["method"].endswith("StartedLoading")
                elif d.get("method") == "Page.javascriptDialogOpening":
                    p = d.get("params") or {}
                    self.dialog = f"{p.get('type')}: {p.get('message', '')[:300]}"
                    asyncio.create_task(self.cmd("Page.handleJavaScriptDialog", {"accept": p.get("type") == "alert"}))
        except Exception:
            pass
        finally:
            for fut in list(self.pending.values()):
                if not fut.done():
                    fut.set_exception(RuntimeError("browser tab connection closed"))
            self.pending.clear()

    async def cmd(self, method: str, params: dict | None = None, timeout: float = 30):
        self.ids += 1
        i = self.ids
        fut = asyncio.get_running_loop().create_future()
        self.pending[i] = fut
        try:
            await self.ws.send_str(json.dumps({"id": i, "method": method, "params": params or {}}))
            d = await asyncio.wait_for(fut, timeout)
        finally:
            self.pending.pop(i, None)
        if "error" in d:
            raise RuntimeError(d["error"].get("message", str(d["error"])))
        return d.get("result") or {}

    async def js(self, expr: str, timeout: float = 20):
        r = await self.cmd("Runtime.evaluate", {"expression": expr, "returnByValue": True, "awaitPromise": True}, timeout)
        if r.get("exceptionDetails"):
            raise RuntimeError((r["exceptionDetails"].get("exception") or {}).get("description") or "script error")
        return (r.get("result") or {}).get("value")

    async def ensure(self, visible: bool):
        await self.start(visible)
        pages = await self._pages()
        if not pages:
            async with aiohttp.ClientSession() as s:
                async with s.put(self.base + "/json/new?about:blank") as r:
                    pages = [await r.json()]
        if (not self.ws or self.ws.closed or not self.reader or self.reader.done()
                or self.target not in [p["id"] for p in pages]):
            await self._attach(pages[0])
        return pages

    async def _follow_new_tab(self, before: set):
        pages = await self._pages()
        new = [p for p in pages if p["id"] not in before]
        if new:
            await self._attach(new[0])
            return True
        return False

    async def settle(self, wait: float = 0.6, limit: float | None = None):
        """Wait until the page has stopped changing: loaded, no request started by the action still running, and no
        change to its text or structure for 0.3 s. Fast pages return in about 0.4 s; `limit` caps slow or restless ones."""
        t0 = time.time()
        limit = limit or (10.0 if wait >= 1.0 else 5.0)
        await asyncio.sleep(0.12)
        while time.time() - t0 < limit:
            now = time.time()
            # requests from before the action, or running for over 2.5 s (streams, long polls), do not count
            busy = self.loading or any(s >= t0 - 1.0 and now - s < 2.5 for s in list(self.inflight.values()))
            if not busy:
                try:
                    state, quiet = await self.js(QUIET_JS, 5)
                    if state == "complete" and quiet >= 300:
                        return
                except Exception:   # the page is being replaced: look again
                    pass
            await asyncio.sleep(0.1)

    async def _front(self):
        """Keep Stotle's tab the visible, focused one: Chrome pauses smooth scrolling, animations and timers in
        background tabs, so clicks that scroll or animate would stop part way."""
        for m, p in (("Page.bringToFront", {}), ("Emulation.setFocusEmulationEnabled", {"enabled": True})):
            try:
                await self.cmd(m, p, 5)
            except Exception:
                pass

    async def helpers(self):
        await self.js(HELPERS_JS, 5)

    async def _snap(self) -> dict:
        await self.helpers()
        return json.loads(await self.js(SNAPSHOT_JS))

    def _head(self, d: dict) -> str:
        out = f"Page: {d['title']}\nAddress: {d['url']}\n"
        if self.dialog:
            out += f"A pop-up appeared and was closed: {self.dialog}\n"
            self.dialog = None
        return out

    def _remember(self, d: dict, text_shown: bool):
        """Keep the page as the model has read it. When its text was not shown, the text it read before stays the
        baseline (nothing, on a new address), so a later change report never skips text the model has not seen."""
        if not text_shown:
            same = self.last and self.last.get("url") == d.get("url")
            d = {**d, "text": self.last.get("text", "") if same else "", "more": False}
        self.last = d

    async def snapshot(self, full_text: bool = True) -> str:
        d = await self._snap()
        self._remember(d, full_text)
        return self._fmt(d, full_text)

    async def changes(self, action: str) -> str:
        """After an action: only what is different from the page as the model last read it (the whole page when the
        address changed or most of it is new), and a plain warning when nothing changed at all."""
        d = await self._snap()
        prev = self.last
        if (prev and action in ("click", "click_at", "press", "drag") and prev.get("url") == d.get("url")
                and all(prev.get(k) == d.get(k) for k in ("text", "els", "title", "sy", "focus"))):
            # nothing yet: some pages answer late (a timer, an animation). Give it a little longer before saying so.
            for _ in range(12):
                await asyncio.sleep(0.1)
                try:
                    if (await self.js(QUIET_JS, 5))[1] < 150 or self.loading:
                        await self.settle(0.3, 3.0)
                        break
                except Exception:
                    await self.settle(0.3, 3.0)
                    break
            d = await self._snap()
        if not prev or prev.get("url") != d.get("url") or not prev.get("text"):
            self._remember(d, True)
            return self._fmt(d, True)
        lines = lambda t: [l.strip() for l in (t or "").splitlines() if l.strip()]
        norm = lambda e: e.replace(" (off screen)", "")
        ref_of = lambda e: (re.match(r"\[(\d+)\]", e) or [None, None])[1]
        old_l, new_l = lines(prev["text"]), lines(d["text"])
        old_s, new_s = set(old_l), set(new_l)
        added, removed = [l for l in new_l if l not in old_s], [l for l in old_l if l not in new_s]
        if sum(map(len, added)) > 0.6 * max(1, sum(map(len, new_l))) and len(added) > 8:   # mostly a new page
            self._remember(d, True)
            return self._fmt(d, True)
        old_e = {norm(e) for e in prev.get("els") or []}
        new_els = [e for e in d["els"] if norm(e) not in old_e]
        now_refs = {ref_of(e) for e in d["els"]}
        gone = [r for r in (ref_of(e) for e in prev.get("els") or []) if r and r not in now_refs]
        if prev.get("hidden") or d.get("hidden"):   # long lists are cut to the nearest 160: "gone" would be guesswork
            gone = []
        scrolled = abs(d.get("sy", 0) - prev.get("sy", 0)) > 2
        focus_moved = bool(d.get("focus")) and d.get("focus") != prev.get("focus")
        self._remember(d, True)
        out = self._head(d)
        if action == "scroll":
            span = max(1, d.get("sh") or 1)
            if not scrolled and not added and not new_els:
                out += ("\nThe page did not move: it is already at the " + ("top" if d.get("sy", 0) <= 2 else "end")
                        + ", or this part scrolls on its own (scroll with its ref, or x and y over it).\n")
            else:
                out += (f"\nNow showing {round(100 * d.get('sy', 0) / span)}%-"
                        f"{min(100, round(100 * (d.get('sy', 0) + d.get('vh', 0)) / span))}% of the page.\n")
            try:
                seen = await self.js(VIEW_TEXT_JS, 8)
            except Exception:
                seen = ""
            out += "\nTEXT ON SCREEN NOW:\n" + (seen or "(none)") + "\n"
            on = [e for e in d["els"] if not e.endswith("(off screen)")]
            out += "\nTHINGS ON SCREEN NOW (use the number as ref):\n" + ("\n".join(on[:80]) or "(none)")
            return out
        if not (added or removed or new_els or gone or scrolled or focus_moved or d.get("title") != prev.get("title")):
            if action in ("click", "click_at", "press", "drag"):
                return out + ("\nNO CHANGE: the page is exactly as before (same text, same controls). The action may have missed "
                              "or done nothing. Check with browser screenshot (or zoom on the spot) before trying again; only a "
                              "picture shows changes inside a canvas, map or video.")
            return out + "\nNothing on the page changed."
        out += "\nWHAT CHANGED (the rest of the page is as you last read it; browser read gives all of it again):\n"
        cut = lambda ls, cap, each: "\n".join(l[:each] for l in ls)[:cap]
        if added:
            out += "\nNew text:\n" + cut(added, 5000, 600) + "\n"
        if removed:
            out += "\nText now gone:\n" + cut(removed, 1200, 120) + "\n"
        if new_els:
            out += "\nNew or changed things you can click or fill:\n" + "\n".join(new_els[:80]) + "\n"
        if gone:
            out += "\nNo longer there: " + ", ".join(f"[{r}]" for r in gone[:60]) + "\n"
        if focus_moved and d.get("focus"):
            out += f"\nThe cursor is now in {('[' + d['focus'] + ']') if d['focus'].isdigit() else d['focus']}.\n"
        if scrolled:
            out += "\nThe page scrolled: positions in an earlier screenshot no longer hold.\n"
        return out.rstrip()

    def _fmt(self, d: dict, full_text: bool = True) -> str:
        out = self._head(d)
        if full_text:
            out += "\nTEXT ON THE PAGE:\n" + (d["text"] or "(empty)") + ("\n[... more text below: scroll to read it]" if d["more"] else "") + "\n"
        out += "\nTHINGS YOU CAN CLICK OR FILL (use the number as ref; on screen first):\n" + ("\n".join(d["els"]) or "(none visible)")
        if d.get("hidden"):
            out += f"\n(+{d['hidden']} more further down the page)"
        return out

    async def marked_screenshot(self) -> str:
        """A screenshot with the numbered things outlined and labelled (the labels are removed right after)."""
        await self.helpers()
        try:
            await self.js(MARKS_JS, 5)
            await asyncio.sleep(0.05)
            return await self.screenshot()
        finally:
            try:
                await self.js("document.getElementById('__stotleMarks')?.remove()", 5)
            except Exception:
                pass

    async def _point(self, a: dict, x_key: str = "x", y_key: str = "y") -> tuple[float, float]:
        """x, y on the 0-1000 scale of the screenshot (0,0 top left) -> page pixels."""
        w, h = await self.js("[innerWidth, innerHeight]", 5)
        def conv(v, size):
            v = float(v)
            return max(0.0, min(size - 1.0, v / 1000.0 * size))
        if a.get(x_key) is None or a.get(y_key) is None:
            raise ValueError("give x and y (0-1000 on the screenshot)")
        if a.get("zoomed"):   # 0-1000 on the zoomed picture -> that part of the page
            if not self.zoom:
                raise ValueError("there is no zoomed picture to point on (the page changed since the zoom): zoom again, "
                                 "or leave out zoomed and use a full screenshot")
            zx, zy, zw, zh = self.zoom
            return zx + conv(a[x_key], zw), zy + conv(a[y_key], zh)
        return conv(a[x_key], w), conv(a[y_key], h)

    async def zoom_in(self, a: dict) -> dict:
        """A close-up of part of the page (drawn again at higher resolution, not stretched), for small or crowded
        things. The model then points on the close-up (zoomed: true) and _point maps it back to the page."""
        await self.helpers()
        w, h = await self.js("[innerWidth, innerHeight]", 5)
        f = max(1.5, min(5.0, float(a.get("factor") or 3)))
        if a.get("ref"):
            await self.js(f"__stotleGet({json.dumps(str(a['ref']))})?.scrollIntoView({{block:'center'}})")
            await asyncio.sleep(0.25)
            box = await self.js(f"__stotleBox({json.dumps(str(a['ref']))})")
            if not box:
                return {"output": f"There is no element [{a['ref']}] on the page now. Use read to get fresh numbers.", "error": True}
            cx, cy = box
        else:
            cx, cy = await self._point(a)
        zw, zh = w / f, h / f
        zx, zy = min(max(0.0, cx - zw / 2), w - zw), min(max(0.0, cy - zh / 2), h - zh)
        d = await self._snap()
        self._remember(d, False)
        inside = set(await self.js(f"[...(window.__stotleEls||[])].filter(([r,e])=>{{if(!e.isConnected)return false;const b=__stotleBox(r);"
                                   f"return b&&b[0]>={zx}&&b[0]<={zx + zw}&&b[1]>={zy}&&b[1]<={zy + zh}}}).map(([r])=>r)", 5) or [])
        listing = [e for e in d["els"] if (re.match(r"\[(\d+)\]", e) or [None, None])[1] in inside]
        sx, sy = await self.js("[scrollX, scrollY]", 5)
        try:
            await self.js(MARKS_JS, 5)
            await asyncio.sleep(0.05)
            r = await self.cmd("Page.captureScreenshot", {"format": "jpeg", "quality": 82, "clip": {
                "x": zx + sx, "y": zy + sy, "width": zw, "height": zh, "scale": f}})
        finally:
            try:
                await self.js("document.getElementById('__stotleMarks')?.remove()", 5)
            except Exception:
                pass
        import base64
        name = f"zoom_{int(time.time())}_{uuid.uuid4().hex[:6]}.jpg"
        (self.shots / name).write_bytes(base64.b64decode(r["data"]))
        self.zoom = (zx, zy, zw, zh)
        k = lambda v, size: round(1000 * v / size)
        return {"output": f"Close-up taken ({f:g}x); you can see it. It shows the part of the page from x {k(zx, w)}-{k(zx + zw, w)}, "
                          f"y {k(zy, h)}-{k(zy + zh, h)} of the full screenshot. Use a ref number when the thing has a pink box. "
                          "Otherwise point on THIS picture: browser_act click_at (or type_at, drag) with zoomed: true and x, y on a "
                          "0-1000 scale of the close-up (0,0 its top left). The close-up stops counting once the page changes.\n\n"
                          "THINGS IN THE CLOSE-UP:\n" + ("\n".join(listing) or "(nothing with a number)"),
                "shots": ["/shots/" + name], "see": True}

    async def ref_at(self, a: dict) -> str | None:
        """Number for the element under x, y (0-1000 scale), for the OK prompt."""
        try:
            await self.ensure(self.visible)
            await self.helpers()
            x, y = await self._point(a)
            return await self.js(f"__stotleRef(__stotleAt({x}, {y}))")
        except Exception:
            return None

    async def _type_live(self, text: str):
        """Type so it can be watched in the Browser panel: a few characters at a time, about 2.5 s at most."""
        if not text:
            return
        step = max(1, -(-len(text) // 90))
        for i in range(0, len(text), step):
            await self.cmd("Input.insertText", {"text": text[i:i + step]})
            await asyncio.sleep(0.028)

    async def _pulse(self, x: float, y: float):
        """A short ring where Stotle clicks, so the click shows in the Browser panel."""
        try:
            await self.js(f"""(()=>{{const d=document.createElement('div');d.dataset.stotleUi='1';d.style.cssText='position:fixed;left:{x - 14}px;top:{y - 14}px;width:28px;height:28px;'
              +'border-radius:50%;border:3px solid rgba(124,108,242,.95);background:rgba(124,108,242,.25);z-index:2147483647;pointer-events:none;'
              +'transition:transform .45s ease-out,opacity .45s ease-out';document.documentElement.appendChild(d);
              requestAnimationFrame(()=>{{d.style.transform='scale(1.9)';d.style.opacity='0'}});setTimeout(()=>d.remove(),600)}})()""", 3)
        except Exception:
            pass

    async def _field_now(self, ref) -> str:
        try:
            v = await self.js(f"(()=>{{const e=__stotleGet({json.dumps(str(ref))});if(!e)return null;"
                              f"return e.isContentEditable?e.innerText:(e.value??'')}})()", 5)
            return "" if v is None else str(v)
        except Exception:
            return ""

    async def _mouse(self, typ: str, x: float, y: float, **kw):
        await self.cmd("Input.dispatchMouseEvent", {"type": typ, "x": x, "y": y, **kw})

    async def screenshot(self) -> str:
        r = await self.cmd("Page.captureScreenshot", {"format": "jpeg", "quality": 70})
        import base64
        name = f"web_{int(time.time())}_{uuid.uuid4().hex[:6]}.jpg"
        (self.shots / name).write_bytes(base64.b64decode(r["data"]))
        return "/shots/" + name

    async def describe(self, ref) -> dict:
        try:
            await self.ensure(self.visible)
            await self.helpers()
            return json.loads(await self.js(DESCRIBE_JS + f"({json.dumps(str(ref))})"))
        except Exception:
            return {"missing": True}

    # ---- actions -------------------------------------------------------------------------
    async def act(self, a: dict, visible: bool) -> dict:
        async with self.lock:
            return await self._act(a, visible)

    async def _act(self, a: dict, visible: bool) -> dict:
        action = (a.get("action") or "read").lower()
        if action in ("show", "hide"):
            await self.stop()
            await self.ensure(action == "show")
            return {"output": "The browser window is now " + ("open on the PC: the user can log in or take over there."
                                                                if action == "show" else "hidden.")}
        if action == "close":
            await self.stop()
            return {"output": "Browser closed."}
        if action in ("click_at", "type_at") and a.get("ref"):   # a number is exact: use it rather than a position
            action = action[:-3]
        await self.ensure(visible if not await self._alive() else self.visible)
        try:
            if await self.js("document.visibilityState", 3) != "visible":
                await self._front()
        except Exception:
            bad_target = self.target
            await self._detach()
            try:
                async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=3)) as s:
                    async with s.put(self.base + "/json/new?about:blank") as r:
                        fresh = await r.json()
                    if bad_target:
                        await s.get(self.base + f"/json/close/{bad_target}")
                await self._attach(fresh)
            except Exception:
                await self.stop()
                await self.ensure(self.visible)
        before = {p["id"] for p in await self._pages()}
        shot = True
        typed_note = ""
        if action == "zoom":
            return await self.zoom_in(a)
        if action not in ("read", "hover", "wait", "tabs", "screenshot"):
            zoomed_point = None
            if a.get("zoomed") and action in ("click_at", "type_at", "drag", "scroll"):   # work the point out before the close-up lapses
                zoomed_point = (await self._point(a), await self._point(a, "x2", "y2") if action == "drag" else None)
            self.zoom = None
            if zoomed_point:
                w, h = await self.js("[innerWidth, innerHeight]", 5)
                a = {**a, "zoomed": False, "x": zoomed_point[0][0] / w * 1000, "y": zoomed_point[0][1] / h * 1000}
                if zoomed_point[1]:
                    a.update(x2=zoomed_point[1][0] / w * 1000, y2=zoomed_point[1][1] / h * 1000)
        if action == "open":
            url = (a.get("url") or "").strip()
            if not re.match(r"^https?://", url):
                url = "https://" + url
            try:
                await self.cmd("Page.navigate", {"url": url}, 20)
            except Exception:
                await self.stop()
                await self.ensure(self.visible)
                await self.cmd("Page.navigate", {"url": url}, 25)
            await self.settle(1.0)
            self.last = None
        elif action == "read":
            shot = False
        elif action == "scroll":
            dy = -1 if (a.get("direction") or "down") == "up" else 1
            if a.get("ref") or (a.get("x") is not None and a.get("y") is not None):   # inside a box or list: wheel over it
                if a.get("ref"):
                    await self.helpers()
                    box = await self.js(f"__stotleBox({json.dumps(str(a['ref']))})")
                    if not box:
                        return {"output": f"There is no element [{a['ref']}] on the page now. Use read to get fresh numbers.", "error": True}
                    x, y = box
                else:
                    x, y = await self._point(a)
                h = await self.js("innerHeight", 5)
                await self._mouse("mouseWheel", x, y, deltaX=0, deltaY=dy * h * 0.6)
            else:
                await self.js(f"window.scrollBy({{top: {dy} * innerHeight * 0.85, behavior: 'instant'}})")
            await self.settle(0.3, 2.5)
        elif action == "back":
            await self.js("history.back()")
            await self.settle(0.8)
        elif action == "screenshot":
            listing = await self.snapshot(full_text=False)
            url = await self.marked_screenshot()
            return {"output": "Screenshot taken; you can see it. Pink numbered boxes mark the things listed below (use the number "
                              "as ref). For something with no number, use browser_act click_at with x and y on a 0-1000 scale of the "
                              "screenshot (0,0 top left, 1000,1000 bottom right).\n\n" + listing, "shots": [url], "see": True}
        elif action == "hover":
            if a.get("ref"):
                await self.helpers()
                await self.js(f"__stotleGet({json.dumps(str(a['ref']))})?.scrollIntoView({{block:'center'}})")
                await asyncio.sleep(0.2)
                box = await self.js(f"__stotleBox({json.dumps(str(a['ref']))})")
                if not box:
                    return {"output": f"There is no element [{a['ref']}] on the page now. Use read to get fresh numbers.", "error": True}
                x, y = box
            else:
                x, y = await self._point(a)
            await self._mouse("mouseMoved", x, y)
            await asyncio.sleep(0.6)
            shot = False
        elif action == "wait":
            want, secs = str(a.get("text") or "").strip(), max(0.5, min(15.0, float(a.get("seconds") or 5)))
            end = time.time() + secs
            found = not want
            while time.time() < end:
                await asyncio.sleep(0.5)
                if want and await self.js(f"(document.body?.innerText||'').toLowerCase().includes({json.dumps(want.lower())})", 5):
                    found = True
                    break
            if want and not found:
                return {"output": f"After {secs:.0f} s the page still does not show \"{want}\".\n\n" + await self.snapshot(full_text=False)}
            shot = False
        elif action in ("tabs", "switch_tab"):
            pages = await self._pages()
            if action == "switch_tab":
                try:
                    target = pages[int(a.get("tab") or 0) - 1]
                except (ValueError, IndexError):
                    return {"output": "No tab with that number. Use tabs to list them.", "error": True}
                await self._attach(target)
                await self.cmd("Page.bringToFront")
                await self.settle(0.3)
            else:
                return {"output": "Open tabs:\n" + "\n".join(f"{i + 1}. {p.get('title') or '(no title)'} - {p.get('url')}"
                                                              + (" (current)" if p["id"] == self.target else "") for i, p in enumerate(pages))}
        elif action in ("click_at", "type_at", "drag"):
            x, y = await self._point(a)
            await self.helpers()
            ref = await self.js(f"__stotleRef(__stotleAt({x}, {y}))")
            d = await self.describe(ref) if ref else {}
            if action == "click_at":
                try:   # what is at that spot, told back to the model so a miss shows at once
                    hit = await self.js(HIT_JS + f"({x}, {y})", 5) or {}
                except Exception:
                    hit = {}
                what = " ".join(v for v in (hit.get("role") or ("link" if hit.get("tag") == "a" else hit.get("tag") or ""),
                                            f"“{hit['name']}”" if hit.get("name") else "") if v)
                if hit.get("clickable"):
                    typed_note = f"Clicked at that spot: it is {('[' + hit['ref'] + '] ') if hit.get('ref') else ''}{what}."
                elif hit.get("picture"):
                    typed_note = (f"Clicked at that spot: it is inside a picture or drawing ({hit.get('tag')}), so there is no "
                                  "way to tell from the page what was hit: check with a screenshot.")
                else:
                    typed_note = (f"WARNING: clicked at that spot, but there is no button, link or field there (it is plain "
                                  f"{what or 'page'}). If you meant something else, zoom in on it and click again.")
                desc = " ".join(str(d.get(k) or "") for k in ("text", "label", "name", "id", "href"))
                if CAPTCHA.search(desc):
                    return {"output": "This is a human-verification check (CAPTCHA). Stotle doesn't click or solve those automatically: "
                                      "ask the user to complete it themselves in the Browser panel beside the chat (or call browser show), then tell you to carry on.", "error": True}
                if PAY_WORDS.search(d.get("text") or "") or PAY_WORDS.search(d.get("label") or ""):
                    return {"output": "This button completes a payment or order. Stotle doesn't do that step: tell the user it is "
                                      "ready and ask them to finish it themselves (in the Browser panel beside the chat).", "error": True}
                n = 2 if a.get("double") else 1
                await self._pulse(x, y)
                await asyncio.sleep(0.25)
                await self._mouse("mouseMoved", x, y)
                for c in range(1, n + 1):
                    await self._mouse("mousePressed", x, y, button="left", clickCount=c)
                    await self._mouse("mouseReleased", x, y, button="left", clickCount=c)
                await self.settle(0.8)
                await self._follow_new_tab(before)
            elif action == "type_at":
                text = str(a.get("text") or "")
                await self._pulse(x, y)
                await self._mouse("mouseMoved", x, y)
                await self._mouse("mousePressed", x, y, button="left", clickCount=1)
                await self._mouse("mouseReleased", x, y, button="left", clickCount=1)
                await asyncio.sleep(0.15)
                await self.js("(()=>{const e=document.activeElement;if(e&&e.select)e.select()})()")
                await self._type_live(text)
                fref = await self.js("__stotleRef(document.activeElement && document.activeElement !== document.body ? document.activeElement : null)")
                fd = await self.describe(fref) if fref else {}
                now = await self._field_now(fref) if fref else ""
                name = (fd.get("label") or fd.get("name") or fd.get("id") or fd.get("tag") or "nothing")[:60]
                typed_note = (f"Typed at that spot into “{name}” [{fref}]; it now shows “{now[:80]}”." if fref and text.strip()[:20] in now
                              else f"WARNING: at that spot the typing went into “{name}”, which now shows “{now[:80]}”. "
                                   "Use type with the field's ref instead.")
                if a.get("submit"):
                    await self._key("Enter")
                    await self.settle(0.8)
                    await self._follow_new_tab(before)
            else:
                x2, y2 = await self._point(a, "x2", "y2")
                await self._mouse("mouseMoved", x, y)
                await self._mouse("mousePressed", x, y, button="left", clickCount=1)
                for k in range(1, 13):
                    await self._mouse("mouseMoved", x + (x2 - x) * k / 12, y + (y2 - y) * k / 12, button="left", buttons=1)
                    await asyncio.sleep(0.02)
                await self._mouse("mouseReleased", x2, y2, button="left", clickCount=1)
                await asyncio.sleep(0.5)
        elif action in ("click", "type", "select", "press"):
            ref = str(a.get("ref") or "")
            if action != "press":
                d = await self.describe(ref)
                if d.get("missing"):
                    return {"output": f"There is no element [{ref}] on the page now. Use read to get fresh numbers.", "error": True}
                desc = " ".join(str(d.get(k) or "") for k in ("text", "label", "name", "id", "href"))
                if action in ("click", "type") and CAPTCHA.search(desc):
                    return {"output": "This is a human-verification check (CAPTCHA). Stotle doesn't click or solve those automatically: "
                                      "ask the user to complete it themselves in the Browser panel beside the chat (or call browser show), then tell you to carry on.", "error": True}
            if action == "click":
                if PAY_WORDS.search(d.get("text") or "") or PAY_WORDS.search(d.get("label") or ""):
                    return {"output": "This button completes a payment or order. Stotle doesn't do that step: tell the user it is "
                                      "ready and ask them to finish it themselves (in the Browser panel beside the chat).", "error": True}
                await self.js(f"__stotleGet(\"{ref}\").scrollIntoView({{block:'center'}})")
                await asyncio.sleep(0.2)
                box = await self.js(f"__stotleBox(\"{ref}\")")
                hit = await self.js(f"__stotleHit(\"{ref}\", {box[0]}, {box[1]})")
                if hit:
                    await self._pulse(box[0], box[1])
                    await asyncio.sleep(0.25)
                    for typ in ("mouseMoved", "mousePressed", "mouseReleased"):
                        await self.cmd("Input.dispatchMouseEvent", {"type": typ, "x": box[0], "y": box[1], "button": "left", "clickCount": 1})
                else:
                    await self.js(f"__stotleGet(\"{ref}\").click()")
                await self.settle(0.8)
                await self._follow_new_tab(before)
            elif action == "type":
                text = str(a.get("text") or "")
                await self.js(f"(()=>{{const e=__stotleGet(\"{ref}\");e.scrollIntoView({{block:'center'}});e.focus();"
                              f"if(e.select)e.select();else document.execCommand('selectAll')}})()")
                box = await self.js(f"__stotleBox(\"{ref}\")")
                if box:
                    await self._pulse(box[0], box[1])
                await self._type_live(text)
                await self.js(f"(()=>{{const e=__stotleGet(\"{ref}\");e.dispatchEvent(new Event('change',{{bubbles:true}}))}})()")
                now = await self._field_now(ref)
                name = (d.get("label") or d.get("name") or d.get("id") or f"[{ref}]")[:60]
                typed_note = (f"Typed into “{name}”; it now shows “{now[:80]}”." if text.strip()[:20] in now
                              else f"WARNING: typed into “{name}” but it now shows “{now[:80]}”, not the text: check the page.")
                if a.get("submit"):
                    await self._key("Enter")
                    await self.settle(0.8)
                    await self._follow_new_tab(before)
            elif action == "select":
                val = json.dumps(str(a.get("text") or a.get("value") or ""))
                ok = await self.js(f"(()=>{{const e=__stotleGet(\"{ref}\");const v={val}.toLowerCase();"
                                   f"const o=[...e.options].find(o=>o.text.trim().toLowerCase()===v||o.value.toLowerCase()===v)||[...e.options].find(o=>o.text.toLowerCase().includes(v));"
                                   f"if(!o)return false;e.value=o.value;e.dispatchEvent(new Event('input',{{bubbles:true}}));e.dispatchEvent(new Event('change',{{bubbles:true}}));return true}})()")
                if not ok:
                    return {"output": "No option like that in the list.", "error": True}
            elif action == "press":
                await self._key(a.get("key") or "Enter")
                await self.settle(0.6)
                await self._follow_new_tab(before)
        else:
            return {"output": f"Unknown browser action {action}", "error": True}
        # a new page is read in full; after an action on the same page only what changed is reported
        text = await (self.snapshot(True) if action in ("open", "read", "back", "switch_tab") else self.changes(action))
        res = {"output": ((typed_note + "\n\n") if typed_note else "") + text[:20000]}
        if shot:
            try:
                res["shots"] = [await self.screenshot()]
            except Exception:
                pass
        return res

    # ---- live view and the user's own input (the side panel in Stotle) ----------------------
    async def view(self, after: int, wait: float = 15) -> dict:
        """The newest frame once it is newer than `after` (waits up to `wait` s)."""
        if not await self._alive():
            return {"running": False}
        if not self.ws or self.ws.closed:
            try:
                await self.ensure(self.visible)
            except Exception as exc:
                return {"running": False, "error": str(exc)}
        if self.seq <= after:
            ev = self.frame_ev
            try:
                await asyncio.wait_for(ev.wait(), wait)
            except asyncio.TimeoutError:
                pass
        if self.seq <= after and self.frame is None:
            try:   # a still page may not send frames: take one picture
                r = await self.cmd("Page.captureScreenshot", {"format": "jpeg", "quality": 60}, 10)
                self.frame, self.seq = r["data"], self.seq + 1
            except Exception:
                pass
        info = {}
        try:
            info = await self.js("({url: location.href, title: document.title, w: innerWidth, h: innerHeight})", 3) or {}
        except Exception:
            pass
        return {"running": True, "seq": self.seq, "busy": self.lock.locked(), "url": info.get("url", ""),
                "title": info.get("title", ""), "w": info.get("w") or self.meta.get("deviceWidth") or 1280,
                "h": info.get("h") or self.meta.get("deviceHeight") or 900,
                "img": ("data:image/jpeg;base64," + self.frame) if (self.frame and self.seq > after) else None}

    async def user_input(self, a: dict) -> dict:
        """What the user does in the panel: their own clicks and typing (so they can log in themselves)."""
        kind = a.get("kind")
        if kind == "navigate":
            await self.ensure(self.visible if await self._alive() else False)
            url = (a.get("url") or "").strip()
            if not re.match(r"^[a-z]+://", url):
                url = ("https://" + url) if "." in url and " " not in url else "https://duckduckgo.com/?q=" + urllib.parse.quote(url)
            await self.cmd("Page.navigate", {"url": url})
            return {"ok": True}
        if not await self._alive():
            return {"ok": False, "error": "the browser is not open"}
        await self.ensure(self.visible)
        self.zoom = None   # the user moved things: an earlier close-up no longer matches
        info = await self.js("[innerWidth, innerHeight]", 3)
        x, y = float(a.get("x") or 0) * info[0], float(a.get("y") or 0) * info[1]
        if kind == "click":
            for typ in ("mouseMoved", "mousePressed", "mouseReleased"):
                await self.cmd("Input.dispatchMouseEvent", {"type": typ, "x": x, "y": y, "button": "left", "clickCount": 1})
        elif kind == "scroll":
            await self.cmd("Input.dispatchMouseEvent", {"type": "mouseWheel", "x": x, "y": y, "deltaX": 0,
                                                        "deltaY": max(-2000, min(2000, float(a.get("dy") or 0)))})
        elif kind == "type":
            await self.cmd("Input.insertText", {"text": str(a.get("text") or "")[:5000]})
        elif kind == "key":
            await self._key(a.get("key") or "Enter")
        elif kind == "back":
            await self.js("history.back()")
        elif kind == "forward":
            await self.js("history.forward()")
        elif kind == "reload":
            await self.cmd("Page.reload")
        return {"ok": True}

    KEYS = {"Enter": 13, "Tab": 9, "Escape": 27, "Backspace": 8, "ArrowDown": 40, "ArrowUp": 38, "ArrowLeft": 37,
            "ArrowRight": 39, "PageDown": 34, "PageUp": 33, "Space": 32, "Home": 36, "End": 35, "Delete": 46}

    async def _key(self, key: str):
        code = self.KEYS.get(key, 13)
        extra = {"text": "\r"} if key == "Enter" else {}
        await self.cmd("Input.dispatchKeyEvent", {"type": "keyDown", "key": key, "code": key, "windowsVirtualKeyCode": code, **extra})
        await self.cmd("Input.dispatchKeyEvent", {"type": "keyUp", "key": key, "code": key, "windowsVirtualKeyCode": code})


def click_needs_ok(d: dict) -> str | None:
    """A note for the approval card when a click would send or submit something; None for ordinary clicks."""
    if d.get("missing"):
        return None
    words = f"{d.get('text', '')} {d.get('label', '')}"
    is_submit = d.get("type") == "submit" or (d.get("tag") == "button" and d.get("inForm") and d.get("type") in ("", "submit"))
    if is_submit or SUBMIT_WORDS.search(words):
        note = f"This presses “{(d.get('text') or d.get('label') or 'a button')[:60]}”, which may send or submit something."
        if d.get("fields"):
            note += "\nWhat the form contains:\n" + "\n".join("• " + f for f in d["fields"][:25])
        return note
    return None


# ------------------------------------------------------------------------------------------
# Screen capture
# ------------------------------------------------------------------------------------------
def grab_screen(shots: Path, max_side: int = 1800) -> str:
    from PIL import ImageGrab
    img = ImageGrab.grab(all_screens=True)
    k = min(1.0, max_side / max(img.size))
    if k < 1:
        img = img.resize((round(img.width * k), round(img.height * k)))
    name = f"screen_{int(time.time())}_{uuid.uuid4().hex[:6]}.jpg"
    img.convert("RGB").save(shots / name, quality=80)
    return "/shots/" + name


# ------------------------------------------------------------------------------------------
# Word and Excel (works on the open, live document when it is open; otherwise opens the file)
# ------------------------------------------------------------------------------------------
def _com(app: str):
    import pythoncom
    import win32com.client
    pythoncom.CoInitialize()
    prog = {"excel": "Excel.Application", "word": "Word.Application"}[app]
    try:
        return win32com.client.GetActiveObject(prog), True
    except Exception:
        o = win32com.client.Dispatch(prog)
        o.Visible = True
        return o, False


def _same(a: str, b: str) -> bool:
    return os.path.normcase(os.path.abspath(a)) == os.path.normcase(os.path.abspath(b))


def _excel_book(xl, path: str | None):
    if path:
        for wb in xl.Workbooks:
            if _same(wb.FullName, path):
                return wb
        if not os.path.exists(path):
            raise FileNotFoundError(f"No file {path}")
        return xl.Workbooks.Open(os.path.abspath(path))
    if xl.Workbooks.Count == 0:
        raise RuntimeError("Excel has no workbook open: give the file path")
    return xl.ActiveWorkbook


def _word_doc(wd, path: str | None):
    if path:
        for d in wd.Documents:
            if _same(d.FullName, path):
                return d
        if not os.path.exists(path):
            raise FileNotFoundError(f"No file {path}")
        return wd.Documents.Open(os.path.abspath(path))
    if wd.Documents.Count == 0:
        raise RuntimeError("Word has no document open: give the file path")
    return wd.ActiveDocument


def _fmt(v) -> str:
    if v is None:
        return ""
    if isinstance(v, float) and v.is_integer():
        return str(int(v))
    return str(v).replace("\t", " ").replace("\n", " ")


def office_sync(a: dict, cwd: str) -> dict:
    app = (a.get("app") or "").lower()
    action = (a.get("action") or "read").lower()
    path = a.get("file")
    if path and not os.path.isabs(path):
        path = os.path.join(cwd, path)
    if app not in ("excel", "word"):
        return {"output": "app must be excel or word", "error": True}
    o, _ = _com(app)
    if action == "list":
        if app == "excel":
            rows = [f"{wb.FullName}: sheets " + ", ".join(ws.Name for ws in wb.Worksheets) for wb in o.Workbooks]
        else:
            rows = [d.FullName for d in o.Documents]
        return {"output": "\n".join(rows) or f"{app.title()} has nothing open."}
    if app == "excel":
        wb = _excel_book(o, path)
        ws = wb.Worksheets(a["sheet"]) if a.get("sheet") else wb.ActiveSheet
        if action == "read":
            rng = ws.Range(a["range"]) if a.get("range") else ws.UsedRange
            vals = rng.Formula if a.get("formulas") else rng.Value
            if not isinstance(vals, tuple):
                vals = ((vals,),)
            lines = ["\t".join(_fmt(c) for c in row[:40]) for row in vals[:300]]
            more = f"\n[... {len(vals) - 300} more rows]" if len(vals) > 300 else ""
            return {"output": f"{wb.Name} / {ws.Name} / {rng.Address}\n" + "\n".join(lines) + more}
        if action == "write":
            vals = a.get("values")
            if not isinstance(vals, list):
                vals = [[vals]]
            vals = [r if isinstance(r, list) else [r] for r in vals]
            top = ws.Range(str(a.get("range") or "A1").split(":")[0])
            r0, c0 = top.Row, top.Column
            width = max(len(r) for r in vals)
            rng = ws.Range(ws.Cells(r0, c0), ws.Cells(r0 + len(vals) - 1, c0 + width - 1))
            rng.Formula = tuple(tuple(list(r) + [""] * (width - len(r))) for r in vals)
            if a.get("save"):
                wb.Save()
            return {"output": f"Wrote {len(vals)} row(s) to {ws.Name}!{rng.Address}" + (" and saved." if a.get("save") else " (not saved yet).")}
        if action == "add_sheet":
            ws2 = wb.Worksheets.Add(After=wb.Worksheets(wb.Worksheets.Count))
            if a.get("sheet_name"):
                ws2.Name = a["sheet_name"]
            return {"output": f"Added sheet {ws2.Name}"}
        if action == "save":
            wb.Save()
            return {"output": f"Saved {wb.FullName}"}
    else:
        doc = _word_doc(o, path)
        if action == "read":
            t = doc.Content.Text.replace("\r", "\n")
            return {"output": f"{doc.FullName} ({doc.Paragraphs.Count} paragraphs)\n\n" + t[:30000] + ("\n[... cut]" if len(t) > 30000 else "")}
        if action == "replace":
            find, rep = a.get("find") or "", a.get("replace_with") or ""
            if not find:
                return {"output": "Give find", "error": True}
            before = doc.Content.Text.count(find)
            # positional: FindText, MatchCase, WholeWord, Wildcards, SoundsLike, AllForms, Forward, Wrap, Format, ReplaceWith, Replace(2 = all)
            doc.Content.Find.Execute(find, True, False, False, False, False, True, 1, False, rep, 2)
            if doc.Content.Text.count(find) == before and before:
                return {"output": "Word did not replace the text.", "error": True}
            if a.get("save"):
                doc.Save()
            return {"output": f"Replaced {before} occurrence(s)." + (" Saved." if a.get("save") else " (not saved yet)")}
        if action == "append":
            doc.Content.InsertAfter("\r" + (a.get("text") or ""))
            if a.get("save"):
                doc.Save()
            return {"output": "Added the text at the end." + (" Saved." if a.get("save") else " (not saved yet)")}
        if action == "save":
            doc.Save()
            return {"output": f"Saved {doc.FullName}"}
    return {"output": f"Unknown {app} action {action}", "error": True}
