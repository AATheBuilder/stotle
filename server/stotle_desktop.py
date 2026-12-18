"""Desktop control for Stotle: see and work the user's own Windows apps (only when the user asks).

How it works
- `look` brings one window to the front (or takes a whole monitor), reads its buttons, fields, menus and lists through
  Windows UI Automation (the desktop's counterpart of a web page's elements), numbers them, and gives the model a
  screenshot with the same numbers drawn on it. Acting by number is exact; x,y on a 0-1000 scale covers the rest.
- Before every click Stotle checks that the numbered thing is still at that place, and afterwards it reports what
  changed on screen (or that nothing did).

Safety rules built in (not left to the model):
- never types into password fields or card / bank / ID fields, and never works Stotle's own window (so it cannot
  press its own approval buttons), Windows security prompts or password managers;
- refuses buttons that complete a payment, and human-verification checks;
- anything that sends, saves, deletes, presses Enter or types into a command window always needs the user's OK;
- Ctrl+Alt+S (or throwing the mouse into the top-left corner of the main screen) stops it at once;
- a small banner at the top of the screen shows while Stotle is working the desktop.
"""
from __future__ import annotations

import asyncio
import ctypes
import ctypes.wintypes as wt
import re
import threading
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from stotle_ext import CAPTCHA, PAY_WORDS, SENSITIVE_FIELD, SUBMIT_WORDS

user32, kernel32, dwmapi = ctypes.windll.user32, ctypes.windll.kernel32, ctypes.windll.dwmapi
user32.WindowFromPoint.argtypes = [wt.POINT]
user32.WindowFromPoint.restype = wt.HWND
user32.GetAncestor.restype = wt.HWND
user32.GetForegroundWindow.restype = wt.HWND
user32.SetThreadDpiAwarenessContext.argtypes = [ctypes.c_void_p]
user32.SetThreadDpiAwarenessContext.restype = ctypes.c_void_p
user32.GetWindow.restype = wt.HWND

STOP_KEYS = [("Ctrl+Alt+S", 0x3, 0x53), ("Ctrl+Alt+X", 0x3, 0x58), ("Ctrl+Alt+F12", 0x3, 0x7B), ("Ctrl+Shift+F12", 0x6, 0x7B)]   # name, modifiers, key: the first one free is used
MAX_SIDE = 1600                 # longest side of the picture the model sees
MAX_LISTED = 150                # numbered things per look

OWN_WINDOW = re.compile(r"^Stotle$|^Stotle\s[-–—]\s.*(Chrome|Edge|Firefox|Brave|Opera|Vivaldi)", re.I)
SECURE_WINDOW = re.compile(r"windows security|user account control|credential|1password|bitwarden|keepass|lastpass|"
                           r"dashlane|nordpass|proton pass|authenticator|password manager", re.I)
SECURE_CLASS = re.compile(r"Credential Dialog|\$\$\$Secure UAP", re.I)
TERMINAL = re.compile(r"ConsoleWindowClass|CASCADIA_HOSTING_WINDOW_CLASS|mintty|PuTTY", re.I)
TERMINAL_EXE = re.compile(r"^(windowsterminal|wt|conhost|mintty|putty|alacritty|wezterm-gui)\.exe$", re.I)
RISKY_KEYS = re.compile(r"^(enter|return|delete|del)$|\bwin\b|alt\+f4|ctrl\+(w|q|enter|shift\+(delete|del|n))|shift\+(delete|del)", re.I)

# UI Automation control types Stotle numbers (things a person clicks, picks or types into)
TYPES = {50000: "button", 50002: "checkbox", 50003: "combo box", 50004: "edit", 50005: "link", 50007: "list item",
         50011: "menu item", 50013: "radio button", 50015: "slider", 50016: "spinner", 50019: "tab", 50024: "tree item",
         50029: "row", 50030: "document", 50031: "split button", 50035: "column header"}
OTHER = {50020: "text", 50006: "picture", 50033: "pane", 50032: "window", 50026: "group", 50025: "custom control",
         50008: "list", 50009: "menu", 50010: "menu bar", 50021: "toolbar", 50018: "tabs", 50023: "tree", 50037: "title bar",
         50017: "status bar", 50036: "table", 50028: "grid"}
P_NAME, P_TYPE, P_RECT, P_ENABLED, P_PASSWORD, P_AUTOID, P_CLASS, P_VALUE = 30005, 30003, 30001, 30010, 30019, 30011, 30012, 30045
P_CONTROL, P_OFFSCREEN = 30016, 30022


class Stopped(Exception):
    pass


class S:   # what Stotle is looking at; only touched on the worker thread (except stop / banner)
    hwnd = None                 # the window being worked (None: a whole screen)
    screen = None               # monitor number when working a whole screen
    view = None                 # (left, top, width, height) in screen pixels of the latest picture
    zoom = None                 # the same for the latest close-up
    refs: dict = {}             # number -> thing
    keys: dict = {}             # identity of a thing -> its number (numbers stay the same from look to look)
    n = 0
    seen: set = set()           # identities the model has been told about
    stop = 0.0                  # when the user pressed the stop key (0: not stopped)
    stop_key = ""               # the stop key in use ("" when none could be registered: the corner still works)
    told = False                # the user has been told how to stop, in this request
    texts: set = set()          # text in the window the model has been told about
    banner = ("", 0.0)          # text and when to hide it
    shots: Path = Path(".")


# ------------------------------------------------------------------------------------------
# One worker thread does all of it: the same COM apartment, DPI setting and order for every call
# ------------------------------------------------------------------------------------------
_local = threading.local()


def _init_thread():
    try:
        user32.SetThreadDpiAwarenessContext(ctypes.c_void_p(-4))   # real pixels on every monitor
    except Exception:
        pass
    import comtypes
    import comtypes.client as cc
    comtypes.CoInitialize()
    cc.GetModule("UIAutomationCore.dll")
    from comtypes.gen import UIAutomationClient as U
    _local.U = U
    _local.auto = cc.CreateObject(U.CUIAutomation8, interface=U.IUIAutomation)


EXEC = ThreadPoolExecutor(max_workers=1, thread_name_prefix="stotle-desktop", initializer=_init_thread)


def _auto():
    return _local.auto, _local.U


# ------------------------------------------------------------------------------------------
# Windows and monitors
# ------------------------------------------------------------------------------------------
def _title(hwnd) -> str:
    n = user32.GetWindowTextLengthW(hwnd)
    b = ctypes.create_unicode_buffer(n + 2)
    user32.GetWindowTextW(hwnd, b, n + 1)
    return b.value


def _class(hwnd) -> str:
    b = ctypes.create_unicode_buffer(256)
    user32.GetClassNameW(hwnd, b, 255)
    return b.value


def _pid(hwnd) -> int:
    p = wt.DWORD()
    user32.GetWindowThreadProcessId(hwnd, ctypes.byref(p))
    return p.value


def _exe(hwnd) -> str:
    h = kernel32.OpenProcess(0x1000, False, _pid(hwnd))
    if not h:
        return ""
    try:
        b, n = ctypes.create_unicode_buffer(520), wt.DWORD(519)
        if kernel32.QueryFullProcessImageNameW(h, 0, b, ctypes.byref(n)):
            return b.value.rsplit("\\", 1)[-1]
        return ""
    finally:
        kernel32.CloseHandle(h)


def _rect(hwnd) -> tuple[int, int, int, int]:
    r = wt.RECT()
    if dwmapi.DwmGetWindowAttribute(wt.HWND(hwnd), 9, ctypes.byref(r), ctypes.sizeof(r)) != 0:   # the visible frame
        user32.GetWindowRect(wt.HWND(hwnd), ctypes.byref(r))
    return r.left, r.top, r.right, r.bottom


def _shown(hwnd) -> bool:
    if not user32.IsWindowVisible(wt.HWND(hwnd)):
        return False
    c = wt.DWORD()
    dwmapi.DwmGetWindowAttribute(wt.HWND(hwnd), 14, ctypes.byref(c), ctypes.sizeof(c))   # hidden store apps, other desktops
    return not c.value


def _top_windows() -> list[int]:
    """Visible top-level windows, front first."""
    out = []
    h = user32.GetWindow(user32.GetDesktopWindow(), 5)   # GW_CHILD: the top of the z-order
    while h:
        if _shown(h):
            l, t, r, b = _rect(h)
            if r - l > 1 and b - t > 1 or user32.IsIconic(wt.HWND(h)):
                out.append(h)
        h = user32.GetWindow(wt.HWND(h), 2)              # GW_HWNDNEXT
    return out


def _app_windows() -> list[int]:
    """The windows a person would call 'open apps' (with a title; no tooltips, taskbar or shell surfaces)."""
    skip = {"Shell_TrayWnd", "Shell_SecondaryTrayWnd", "Progman", "WorkerW", "tooltips_class32", "Windows.UI.Core.CoreWindow",
            "XamlExplorerHostIslandWindow", "TopLevelWindowForOverflowXamlIsland", "TkTopLevel"}
    return [h for h in _top_windows() if _title(h).strip() and _class(h) not in skip
            and not (user32.GetWindowLongW(wt.HWND(h), -20) & 0x80)]   # WS_EX_TOOLWINDOW


def _root_at(x: float, y: float):
    h = user32.WindowFromPoint(wt.POINT(int(x), int(y)))
    return user32.GetAncestor(wt.HWND(h), 2) if h else None   # GA_ROOT


def _blocked(hwnd) -> str | None:
    """Why Stotle will not work this window, or None."""
    if not hwnd:
        return None
    t, c = _title(hwnd), _class(hwnd)
    if OWN_WINDOW.search(t.strip()):
        return "that is Stotle's own window: Stotle does not click or type in its own chat"
    if SECURE_WINDOW.search(t) or SECURE_CLASS.search(c):
        return f"“{t[:60]}” is a security or password window: the user works those themselves"
    return None


def _monitors() -> list[tuple[int, int, int, int]]:
    out = []
    proc = ctypes.WINFUNCTYPE(ctypes.c_int, ctypes.c_void_p, ctypes.c_void_p, ctypes.POINTER(wt.RECT), ctypes.c_void_p)

    def cb(_m, _dc, r, _d):
        out.append((r.contents.left, r.contents.top, r.contents.right, r.contents.bottom))
        return 1
    user32.EnumDisplayMonitors(None, None, proc(cb), 0)
    return sorted(out, key=lambda r: (r != _primary(out), r[0], r[1]))   # the main screen is 1


def _primary(mons) -> tuple:
    return next((m for m in mons if m[0] == 0 and m[1] == 0), mons[0] if mons else (0, 0, 1920, 1080))


def _focus(hwnd) -> bool:
    if user32.IsIconic(wt.HWND(hwnd)):
        user32.ShowWindow(wt.HWND(hwnd), 9)   # SW_RESTORE
        time.sleep(0.25)
    if user32.GetForegroundWindow() == hwnd:
        return True
    fg = user32.GetForegroundWindow()
    me, other = kernel32.GetCurrentThreadId(), user32.GetWindowThreadProcessId(wt.HWND(fg), None) if fg else 0
    if other and other != me:
        user32.AttachThreadInput(me, other, True)
    try:
        user32.BringWindowToTop(wt.HWND(hwnd))
        user32.SetForegroundWindow(wt.HWND(hwnd))
    finally:
        if other and other != me:
            user32.AttachThreadInput(me, other, False)
    if user32.GetForegroundWindow() != hwnd:   # Windows refused: a tap of Alt lifts the restriction
        user32.keybd_event(0x12, 0, 0, 0)
        user32.SetForegroundWindow(wt.HWND(hwnd))
        user32.keybd_event(0x12, 0, 2, 0)
    time.sleep(0.25)
    return user32.GetForegroundWindow() == hwnd


# ------------------------------------------------------------------------------------------
# Pictures
# ------------------------------------------------------------------------------------------
def _grab(box):
    from PIL import ImageGrab
    l, t, w, h = box
    return ImageGrab.grab(bbox=(int(l), int(t), int(l + w), int(t + h)), all_screens=True)


def _small(box):
    im = _grab(box).convert("L")
    return im.resize((max(1, im.width // 4), max(1, im.height // 4)))


def _differ(a, b) -> float:
    """Share of the picture that changed (0-1)."""
    from PIL import ImageChops
    if a.size != b.size:
        return 1.0
    h = ImageChops.difference(a, b).point(lambda v: 255 if v > 18 else 0).histogram()
    return h[255] / max(1, a.width * a.height)


def _settle(box, limit: float = 2.5):
    """Wait until the screen has stopped changing (two equal looks 0.12 s apart)."""
    t0 = time.time()
    time.sleep(0.15)
    prev = _small(box)
    while time.time() - t0 < limit:
        time.sleep(0.12)
        cur = _small(box)
        if _differ(prev, cur) < 0.0005 and time.time() - t0 >= 0.3:
            return
        prev = cur


def _save(img, prefix: str, marks: list | None = None, box=None) -> str:
    from PIL import Image, ImageDraw, ImageFont
    k = min(1.0, MAX_SIDE / max(img.size))
    if k < 1:
        img = img.resize((round(img.width * k), round(img.height * k)), Image.LANCZOS)
    elif max(img.size) < 700:       # a small close-up: enlarge so small print is easy to read
        k = min(3.0, 1100 / max(img.size))
        img = img.resize((round(img.width * k), round(img.height * k)), Image.LANCZOS)
    img = img.convert("RGB")
    if marks and box:
        d = ImageDraw.Draw(img)
        try:
            font = ImageFont.truetype("arialbd.ttf", 13)
        except Exception:
            font = ImageFont.load_default()
        for ref, (l, t, r, b) in marks:
            x0, y0, x1, y1 = (l - box[0]) * k, (t - box[1]) * k, (r - box[0]) * k, (b - box[1]) * k
            if x1 < 0 or y1 < 0 or x0 > img.width or y0 > img.height:
                continue
            d.rectangle([x0, y0, x1, y1], outline=(255, 0, 110), width=2)
            tw = d.textlength(ref, font=font) + 6
            ly = y0 - 15 if y0 >= 15 else y0
            d.rectangle([x0, ly, x0 + tw, ly + 15], fill=(255, 0, 110))
            d.text((x0 + 3, ly), ref, fill=(255, 255, 255), font=font)
    name = f"{prefix}_{int(time.time())}_{uuid.uuid4().hex[:6]}.jpg"
    img.save(S.shots / name, quality=82)
    return "/shots/" + name


# ------------------------------------------------------------------------------------------
# Reading a window: its numbered things and its text
# ------------------------------------------------------------------------------------------
def _scan(hwnd) -> tuple[list[dict], list[str]]:
    auto, U = _auto()
    try:
        root = auto.ElementFromHandle(hwnd)
        cr = auto.CreateCacheRequest()
        for p in (P_NAME, P_TYPE, P_RECT, P_ENABLED, P_PASSWORD, P_AUTOID, P_CLASS, P_VALUE):
            cr.AddProperty(p)
        cond = auto.CreateAndCondition(auto.CreatePropertyCondition(P_CONTROL, True), auto.CreatePropertyCondition(P_OFFSCREEN, False))
        arr = root.FindAllBuildCache(U.TreeScope_Descendants, cond, cr)
        count = arr.Length
    except Exception:
        return [], []
    els, texts = [], []
    for i in range(min(count, 4000)):
        try:
            e = arr.GetElement(i)
            ct = e.CachedControlType
            name = (e.CachedName or "").replace("\r", " ").replace("\n", " ").strip()
            if ct == 50020:
                if name:
                    texts.append(name)
                continue
            if ct not in TYPES:
                continue
            r = e.CachedBoundingRectangle
            if r.right - r.left < 3 or r.bottom - r.top < 3:
                continue
            pw = bool(e.CachedIsPassword)
            val = "" if pw else str(e.GetCachedPropertyValue(P_VALUE) or "")
            els.append({"type": TYPES[ct], "ct": ct, "name": name[:80], "rect": (r.left, r.top, r.right, r.bottom), "root": hwnd,
                        "pw": pw, "enabled": bool(e.CachedIsEnabled), "value": val.replace("\n", " ")[:60],
                        "id": e.CachedAutomationId or "", "cls": e.CachedClassName or ""})
        except Exception:
            continue
    return els, texts


def _roots() -> list[int]:
    """The windows to read: the worked window with its own menus, drop-downs and dialogs; or a screen's front windows."""
    tops = _top_windows()
    if S.hwnd:
        pid = _pid(S.hwnd)
        return [h for h in tops if h == S.hwnd or (_pid(h) == pid and not user32.IsIconic(wt.HWND(h)))
                or _class(h) == "#32768"][:8]   # #32768: a classic pop-up menu
    l, t, w, h_ = S.view
    out = []
    for h in tops:
        a, b, c, d = _rect(h)
        if not user32.IsIconic(wt.HWND(h)) and a < l + w and c > l and b < t + h_ and d > t and not _blocked(h):
            out.append(h)
    return out[:8]


def _collect() -> tuple[list[dict], list[str]]:
    """Everything numbered that can really be reached (not covered by another window), in reading order."""
    roots = _roots()
    rootset = set(roots)
    els, texts = [], []
    for h in roots:
        e, t = _scan(h)
        els += e
        texts += t
    out, used = [], {}
    for e in sorted(els, key=lambda e: (e["rect"][1] // 12, e["rect"][0])):
        l, t, r, b = e["rect"]
        cx, cy = (l + r) / 2, (t + b) / 2
        if _root_at(cx, cy) not in rootset:
            continue
        base = (e["type"], e["name"], e["id"], e["cls"])
        k = used[base] = used.get(base, 0) + 1
        key = base + (k,)
        if key not in S.keys:
            S.n += 1
            S.keys[key] = str(S.n)
        e["key"], e["ref"] = key, S.keys[key]
        out.append(e)
        if len(out) >= MAX_LISTED:
            break
    S.refs = {e["ref"]: e for e in out}
    seen, uniq = set(), []
    for t in texts:
        if t not in seen:
            seen.add(t)
            uniq.append(t)
    return out, uniq


def _line(e: dict) -> str:
    s = f"[{e['ref']}] {e['type']}"
    if e["name"]:
        s += f" “{e['name']}”"
    elif e["id"]:
        s += f" (no name; id {e['id'][:30]})"
    if e["pw"]:
        s += " (password field: Stotle cannot type here)"
    elif e["value"] and e["value"] != e["name"]:
        s += f" value=“{e['value']}”"
    if not e["enabled"]:
        s += " (greyed out)"
    return s


def _where() -> str:
    if S.hwnd:
        return f"window “{_title(S.hwnd)[:80]}” ({_exe(S.hwnd) or 'app'})"
    return f"screen {S.screen}"


def _pick_window(want) -> int | None:
    apps = _app_windows()
    if want in (None, ""):
        if S.hwnd and user32.IsWindow(wt.HWND(S.hwnd)) and _shown(S.hwnd):
            return S.hwnd
        return next((h for h in apps if not _blocked(h) and not user32.IsIconic(wt.HWND(h))), None)
    w = str(want).strip()
    if w.isdigit() and 1 <= int(w) <= len(apps):
        return apps[int(w) - 1]
    lw = w.lower()
    return next((h for h in apps if lw in _title(h).lower()), None) or next((h for h in apps if lw in _exe(h).lower()), None)


def _windows_text() -> str:
    apps = _app_windows()
    fg = user32.GetForegroundWindow()
    rows = []
    for i, h in enumerate(apps, 1):
        note = " (minimised)" if user32.IsIconic(wt.HWND(h)) else ""
        note += " (in front)" if h == fg else ""
        note += " (Stotle does not work this one)" if _blocked(h) else ""
        rows.append(f"{i}. “{_title(h)[:90]}” - {_exe(h) or 'app'}{note}")
    mons = _monitors()
    return ("OPEN WINDOWS (front first; use the number or part of the title as window):\n" + ("\n".join(rows) or "(none)")
            + f"\n\nScreens: {len(mons)} (" + ", ".join(f"{i}: {m[2] - m[0]}x{m[3] - m[1]}" for i, m in enumerate(mons, 1)) + ")")


# ------------------------------------------------------------------------------------------
# Looking
# ------------------------------------------------------------------------------------------
def _look(a: dict) -> dict:
    if a.get("screen"):
        mons = _monitors()
        try:
            m = mons[int(a["screen"]) - 1]
        except (ValueError, IndexError):
            return {"output": f"There is no screen {a['screen']}; this PC has {len(mons)}.", "error": True}
        target = (None, int(a["screen"]), (m[0], m[1], m[2] - m[0], m[3] - m[1]))
    else:
        h = _pick_window(a.get("window"))
        if not h:
            return {"output": "No such window is open.\n\n" + _windows_text(), "error": True}
        why = _blocked(h)
        if why:
            return {"output": f"Stotle will not work that window: {why}.", "error": True}
        _focus(h)
        l, t, r, b = _rect(h)
        target = (h, None, (l, t, r - l, b - t))
    if (S.hwnd, S.screen) != target[:2]:
        S.keys, S.n, S.seen, S.texts = {}, 0, set(), set()
    S.hwnd, S.screen, S.view, S.zoom = target[0], target[1], target[2], None
    if S.hwnd:   # the window's own menus and drop-downs may reach past its edge: show them too
        vs = (user32.GetSystemMetrics(76), user32.GetSystemMetrics(77), user32.GetSystemMetrics(78), user32.GetSystemMetrics(79))
        l, t, r, b = target[2][0], target[2][1], target[2][0] + target[2][2], target[2][1] + target[2][3]
        for h in _roots():
            if h != S.hwnd:
                a2, b2, c2, d2 = _rect(h)
                l, t, r, b = min(l, a2), min(t, b2), max(r, c2), max(b, d2)
        l, t = max(l, vs[0]), max(t, vs[1])
        r, b = min(r, vs[0] + vs[2]), min(b, vs[1] + vs[3])
        S.view = (l, t, r - l, b - t)
    _settle(S.view, 1.2)
    els, texts = _collect()
    S.seen = {e["key"] for e in els}
    S.texts = set(texts)
    url = _save(_grab(S.view), "desk", [(e["ref"], e["rect"]) for e in els], S.view)
    text = "\n".join(texts)[:3000]
    out = (f"You are looking at {_where()}; you can see the picture. Pink numbered boxes mark the things listed below: use the "
           "number as ref with desktop_act (exact). For anything without a number use click_at with x, y on a 0-1000 scale of "
           "this picture (0,0 top left, 1000,1000 bottom right); for small things take a desktop zoom first.\n"
           + (f"\nTEXT IN THE WINDOW:\n{text}\n" if text else "")
           + "\nTHINGS YOU CAN CLICK OR TYPE IN:\n" + ("\n".join(_line(e) for e in els) or
                                                        "(this app does not list its controls: work from the picture with click_at)"))
    return {"output": out, "shots": [url], "see": True}


def _point(a: dict, xk: str = "x", yk: str = "y") -> tuple[float, float]:
    if a.get(xk) is None or a.get(yk) is None:
        raise ValueError("give a ref, or x and y (0-1000 on the picture)")
    if a.get("zoomed"):
        if not S.zoom:
            raise ValueError("there is no close-up to point on (the screen changed since the zoom): zoom again, or leave out zoomed")
        box = S.zoom
    elif S.view:
        box = S.view
    else:
        raise ValueError("look first (desktop look), so the positions mean something")
    conv = lambda v, size: max(0.0, min(size - 1.0, float(v) / 1000.0 * size))
    return box[0] + conv(a[xk], box[2]), box[1] + conv(a[yk], box[3])


def _zoom(a: dict) -> dict:
    if not S.view:
        return {"output": "Look first (desktop look).", "error": True}
    f = max(1.5, min(6.0, float(a.get("factor") or 3)))
    if a.get("ref"):
        e = S.refs.get(str(a["ref"]))
        if not e:
            return {"output": f"There is no [{a['ref']}] now. Look again for fresh numbers.", "error": True}
        cx, cy = (e["rect"][0] + e["rect"][2]) / 2, (e["rect"][1] + e["rect"][3]) / 2
    else:
        cx, cy = _point(a)
    l, t, w, h = S.view
    zw, zh = w / f, h / f
    zx, zy = min(max(l, cx - zw / 2), l + w - zw), min(max(t, cy - zh / 2), t + h - zh)
    S.zoom = (zx, zy, zw, zh)
    inside = [e for e in S.refs.values() if zx <= (e["rect"][0] + e["rect"][2]) / 2 <= zx + zw and zy <= (e["rect"][1] + e["rect"][3]) / 2 <= zy + zh]
    url = _save(_grab(S.zoom), "deskzoom", [(e["ref"], e["rect"]) for e in inside], S.zoom)
    k = lambda v, o, size: round(1000 * (v - o) / size)
    return {"output": f"Close-up taken ({f:g}x); you can see it. It shows x {k(zx, l, w)}-{k(zx + zw, l, w)}, y {k(zy, t, h)}-{k(zy + zh, t, h)} "
                      "of the full picture. Use a ref number when the thing has a pink box. Otherwise point on THIS picture: "
                      "desktop_act click_at with zoomed: true and x, y on a 0-1000 scale of the close-up. The close-up stops counting "
                      "once you act.\n\nTHINGS IN THE CLOSE-UP:\n" + ("\n".join(_line(e) for e in inside) or "(nothing with a number)"),
            "shots": [url], "see": True}


# ------------------------------------------------------------------------------------------
# Mouse and keyboard
# ------------------------------------------------------------------------------------------
class _KI(ctypes.Structure):
    _fields_ = [("wVk", wt.WORD), ("wScan", wt.WORD), ("dwFlags", wt.DWORD), ("time", wt.DWORD), ("dwExtraInfo", ctypes.c_void_p)]


class _MI(ctypes.Structure):
    _fields_ = [("dx", wt.LONG), ("dy", wt.LONG), ("mouseData", wt.DWORD), ("dwFlags", wt.DWORD), ("time", wt.DWORD),
                ("dwExtraInfo", ctypes.c_void_p)]


class _IU(ctypes.Union):
    _fields_ = [("ki", _KI), ("mi", _MI)]


class _INPUT(ctypes.Structure):
    _fields_ = [("type", wt.DWORD), ("u", _IU)]


def _send(*inputs):
    arr = (_INPUT * len(inputs))(*inputs)
    user32.SendInput(len(inputs), arr, ctypes.sizeof(_INPUT))


def _key(vk: int, up: bool = False, ext: bool = False):
    return _INPUT(1, _IU(ki=_KI(vk, 0, (2 if up else 0) | (1 if ext else 0), 0, None)))


def _char(ch: str, up: bool = False):
    return _INPUT(1, _IU(ki=_KI(0, ord(ch), 4 | (2 if up else 0), 0, None)))   # KEYEVENTF_UNICODE


VK = {"enter": 13, "return": 13, "tab": 9, "esc": 27, "escape": 27, "backspace": 8, "space": 32, "delete": 46, "del": 46,
      "insert": 45, "home": 36, "end": 35, "pageup": 33, "pagedown": 34, "up": 38, "down": 40, "left": 37, "right": 39,
      "ctrl": 17, "control": 17, "alt": 18, "shift": 16, "win": 91, "windows": 91, "menu": 93, "printscreen": 44,
      **{f"f{i}": 111 + i for i in range(1, 13)}}
EXT = {46, 45, 36, 35, 33, 34, 38, 40, 37, 39, 91, 93}


def _combo(text: str) -> list[int]:
    out = []
    for part in [p.strip().lower() for p in re.split(r"\s*\+\s*", text.strip()) if p.strip()]:
        if part in VK:
            out.append(VK[part])
        elif len(part) == 1:
            v = user32.VkKeyScanW(ord(part)) & 0xFF
            if v == 0xFF:
                raise ValueError(f"unknown key “{part}”")
            out.append(v)
        else:
            raise ValueError(f"unknown key “{part}” (use names like ctrl+s, alt+tab, enter, f5, down)")
    return out


def _press(text: str):
    keys = _combo(text)
    for v in keys:
        _send(_key(v, ext=v in EXT))
        time.sleep(0.02)
    for v in reversed(keys):
        _send(_key(v, True, v in EXT))
        time.sleep(0.02)


def _type(text: str):
    for i, ch in enumerate(text.replace("\r\n", "\n")):
        if i % 20 == 0:
            _check_stop()
        if ch == "\n":
            _send(_key(13), _key(13, True))
        elif ch == "\t":
            _send(_key(9), _key(9, True))
        else:
            for unit in ([ch] if ord(ch) < 0x10000 else   # outside the basic plane: sent as its two UTF-16 halves
                         [chr(0xD800 + ((ord(ch) - 0x10000) >> 10)), chr(0xDC00 + ((ord(ch) - 0x10000) & 0x3FF))]):
                _send(_char(unit), _char(unit, True))
        time.sleep(0.008)


def _glide(x: float, y: float):
    """Move the pointer there in a short glide, so the user can follow it and hover effects fire."""
    p = wt.POINT()
    user32.GetCursorPos(ctypes.byref(p))
    for k in range(1, 9):
        user32.SetCursorPos(int(p.x + (x - p.x) * k / 8), int(p.y + (y - p.y) * k / 8))
        time.sleep(0.012)
    user32.SetCursorPos(int(x), int(y))
    time.sleep(0.05)


def _click(x: float, y: float, right: bool = False, double: bool = False):
    _glide(x, y)
    down, up = (8, 16) if right else (2, 4)
    for _ in range(2 if double else 1):
        user32.mouse_event(down, 0, 0, 0, 0)
        time.sleep(0.03)
        user32.mouse_event(up, 0, 0, 0, 0)
        time.sleep(0.06)


# ------------------------------------------------------------------------------------------
# What is at a point, and the rules
# ------------------------------------------------------------------------------------------
def _at(x: float, y: float) -> list[dict]:
    """The thing under a point and its parents (nearest first)."""
    auto, _U = _auto()
    out = []
    try:
        e = auto.ElementFromPoint(wt.POINT(int(x), int(y)))
        walker = auto.ControlViewWalker
        for _ in range(6):
            if not e:
                break
            r = e.CurrentBoundingRectangle
            out.append({"ct": e.CurrentControlType, "name": (e.CurrentName or "").replace("\n", " ").strip()[:80],
                        "pw": bool(e.CurrentIsPassword), "rect": (r.left, r.top, r.right, r.bottom)})
            e = walker.GetParentElement(e)
    except Exception:
        pass
    return out


def _focused() -> dict:
    auto, _U = _auto()
    try:
        e = auto.GetFocusedElement()
        ct = e.CurrentControlType
        pw = bool(e.CurrentIsPassword)
        val = "" if pw else str(e.GetCurrentPropertyValue(P_VALUE) or "")
        return {"ct": ct, "name": (e.CurrentName or "").strip()[:80], "pw": pw, "value": val, "type": TYPES.get(ct) or OTHER.get(ct) or "control"}
    except Exception:
        return {}


def _describe(chain: list[dict]) -> tuple[str, bool]:
    """Words for the thing at a point, and whether it is something meant to be clicked."""
    for c in chain[:4]:
        if c["ct"] in TYPES and c["ct"] != 50030:
            return f"{TYPES[c['ct']]}" + (f" “{c['name']}”" if c["name"] else ""), True
    if not chain:
        return "", False
    c = chain[0]
    return (OTHER.get(c["ct"]) or TYPES.get(c["ct"]) or "area") + (f" “{c['name']}”" if c["name"] else ""), False


def _check_stop():
    p = wt.POINT()
    user32.GetCursorPos(ctypes.byref(p))
    if 0 <= p.x <= 2 and 0 <= p.y <= 2 and not S.stop:
        S.stop = time.time()
    if S.stop:
        _banner("Stotle has stopped working your screen", 4)
        raise Stopped()


def _target(a: dict) -> dict:
    """Where an action lands and what is there: point, the numbered thing (if by ref), the window, words for the approval."""
    action = a.get("action")
    t = {"x": None, "y": None, "el": None, "root": None, "what": "", "names": ""}
    if action in ("click", "type", "scroll", "hover") and a.get("ref"):
        e = S.refs.get(str(a["ref"]))
        if not e:
            raise ValueError(f"there is no [{a['ref']}] now: look again (desktop look) for fresh numbers")
        t.update(x=(e["rect"][0] + e["rect"][2]) / 2, y=(e["rect"][1] + e["rect"][3]) / 2, el=e, root=e["root"],
                 what=f"{e['type']}" + (f" “{e['name']}”" if e["name"] else ""), names=e["name"])
    elif a.get("x") is not None and a.get("y") is not None:
        x, y = _point(a)
        chain = _at(x, y)
        what, _ok = _describe(chain)
        t.update(x=x, y=y, root=_root_at(x, y), what=what, names=" ".join(c["name"] for c in chain[:3]), chain=chain)
    else:
        t["root"] = S.hwnd or user32.GetForegroundWindow()
    return t


def _note(a: dict) -> str | None:
    """What to show the user for actions that always need their OK; None for ordinary ones."""
    try:
        action = a.get("action")
        t = _target(a)
        win = t["root"] or S.hwnd or user32.GetForegroundWindow()
        title = _title(win)[:70] if win else "the screen"
        if action in ("click", "click_at") and SUBMIT_WORDS.search(t["names"] or ""):
            return f"This presses {t['what'] or 'a button'} in “{title}”, which may send, save or delete something."
        if action in ("type", "type_at"):
            text = str(a.get("text") or "")
            if win and (TERMINAL.search(_class(win)) or TERMINAL_EXE.search(_exe(win))):
                return f"This types into a command window (“{title}”):\n{text[:400]}"
            if a.get("submit") or "\n" in text:
                return f"This types into “{title}” and presses Enter, which may send or run it:\n{text[:400]}"
        if action == "press" and RISKY_KEYS.search(str(a.get("key") or "enter").replace(" ", "")):
            return f"This presses {a.get('key') or 'Enter'} in “{title}”."
    except Exception:
        return None
    return None


# ------------------------------------------------------------------------------------------
# Acting
# ------------------------------------------------------------------------------------------
def _report(before, fg_before, note: str) -> dict:
    """After an action: wait for the screen to settle, then say what changed (or that nothing did)."""
    box = S.view or S.zoom
    _settle(box)
    after = _small(box)
    changed = _differ(before, after)
    fg = user32.GetForegroundWindow()
    els, texts = _collect()
    new_text = [t for t in texts if t not in S.texts]
    S.texts |= set(texts)
    new = [e for e in els if e["key"] not in S.seen]
    now = {e["key"] for e in els}
    gone = len(S.seen - now)
    S.seen |= now
    out = note + ("\n\n" if note else "")
    moved = fg and fg != fg_before and fg != S.hwnd and (not S.hwnd or _pid(fg) != _pid(S.hwnd))
    if moved:
        out += f"A different window is now in front: “{_title(fg)[:80]}” ({_exe(fg)}). Use desktop look to see it.\n"
    if changed < 0.0008 and not new and not gone and not moved and not new_text:
        out += ("NO CHANGE: the screen looks exactly as before. The action may have missed or done nothing (apps running as "
                "administrator ignore Stotle). Take a desktop look or zoom before trying again; do not repeat the same action.")
    else:
        out += f"The screen changed ({max(0.1, round(changed * 100, 1)):g}% of the picture)."
        if not (new or gone or new_text or moved) and changed < 0.03 and not note.startswith("Typed"):
            out += (" No new text or controls appeared, so this may only be a highlight or the cursor moving: if you expected "
                    "more, check with desktop look.")
        if new_text:
            out += "\n\nNEW TEXT:\n" + "\n".join(t[:300] for t in new_text[:30])[:2500]
        if new:
            out += "\n\nNEW ON SCREEN:\n" + "\n".join(_line(e) for e in new[:40])
            if len(new) > 40:
                out += f"\n(+{len(new) - 40} more: desktop look shows everything)"
        if gone:
            out += f"\n\n{gone} thing(s) from before are no longer shown."
        f = _focused()
        if f.get("ct") in (50004, 50030, 50003):
            out += f"\n\nThe cursor is in: {f['type']}" + (f" “{f['name']}”" if f.get("name") else "") + \
                   (" (a password field: Stotle will not type here)" if f.get("pw") else "")
        if changed > 0.25 or len(new) > 25:
            out += "\n\nMuch of the picture is new: take a fresh desktop look before pointing by x,y."
    res = {"output": out}
    try:
        res["shots"] = [_save(_grab(box), "deskafter")]
    except Exception:
        pass
    return res


def _act(a: dict) -> dict:
    action = (a.get("action") or "").lower()
    if action in ("click_at", "type_at") and a.get("ref"):
        action = action[:-3]
        a = {**a, "action": action}
    if action not in ("click", "click_at", "type", "type_at", "press", "scroll", "drag", "hover"):
        return {"output": f"Unknown desktop action {action}.", "error": True}
    if not S.view:
        return {"output": "Look first (desktop look), so Stotle knows which window to work.", "error": True}
    _check_stop()
    t = _target(a)
    drag_to = _point(a, "x2", "y2") if action == "drag" else None
    S.zoom = None
    if S.hwnd and not user32.IsWindow(wt.HWND(S.hwnd)):
        return {"output": "That window has closed. Use desktop look to choose another.", "error": True}
    # bring the worked window forward (the user may have clicked back into the chat to approve)
    home = t["el"]["root"] if t["el"] else S.hwnd
    if home and user32.GetForegroundWindow() != home and _pid(user32.GetForegroundWindow() or 0) != _pid(home):
        _focus(home)
    root = _root_at(t["x"], t["y"]) if t["x"] is not None else user32.GetForegroundWindow()
    why = _blocked(root)
    if why:
        return {"output": f"Stotle will not do that: {why}.", "error": True}
    note = ""
    if t["x"] is not None:
        chain = _at(t["x"], t["y"])
        names = " ".join(c["name"] for c in chain[:3])
        if action in ("click", "click_at"):
            if CAPTCHA.search(names):
                return {"output": "This is a human-verification check. Stotle does not click those: ask the user to do it, then carry on.", "error": True}
            if PAY_WORDS.search(chain[0]["name"] if chain else "") or (t["el"] and PAY_WORDS.search(t["el"]["name"])):
                return {"output": "This button completes a payment or order. Stotle does not do that step: tell the user it is "
                                  "ready and let them press it.", "error": True}
        if t["el"]:      # by number: the thing must still be at that place
            e = t["el"]
            same = any(c["ct"] == e["ct"] and c["name"][:80] == e["name"] for c in chain) or \
                   (not e["name"] and any(c["ct"] == e["ct"] for c in chain))
            if not same:
                there, _ok = _describe(chain)
                return {"output": f"[{e['ref']}] {e['type']} “{e['name']}” is no longer at that place (there is now {there or 'something else'}): "
                                  "the screen changed. Take a fresh desktop look.", "error": True}
        elif action in ("click_at", "type_at"):
            what, ok = _describe(chain)
            note = (f"At that spot: {what}." if ok else
                    f"At that spot there is no standard button or field (it is {what or 'a plain area'}); if you meant something "
                    "else, zoom in and point again.")
    fg_before = user32.GetForegroundWindow()
    before = _small(S.view)
    _banner(f"Stotle is working your screen  ·  {_how_to_stop()}", 6)
    if action in ("click", "click_at"):
        _click(t["x"], t["y"], right=bool(a.get("right")), double=bool(a.get("double")))
    elif action == "hover":
        _glide(t["x"], t["y"])
        time.sleep(0.5)
    elif action == "scroll":
        if t["x"] is None:
            l, tp, w, h = S.view
            t["x"], t["y"] = l + w / 2, tp + h / 2
        _glide(t["x"], t["y"])
        n = max(1, min(20, int(a.get("amount") or 3)))
        for _ in range(n):
            user32.mouse_event(0x0800, 0, 0, (120 if (a.get("direction") or "down") == "up" else -120) & 0xFFFFFFFF, 0)
            time.sleep(0.03)
    elif action == "drag":
        _glide(t["x"], t["y"])
        user32.mouse_event(2, 0, 0, 0, 0)
        time.sleep(0.08)
        for k in range(1, 16):
            user32.SetCursorPos(int(t["x"] + (drag_to[0] - t["x"]) * k / 15), int(t["y"] + (drag_to[1] - t["y"]) * k / 15))
            time.sleep(0.02)
        user32.mouse_event(4, 0, 0, 0, 0)
    elif action == "press":
        _press(str(a.get("key") or "enter"))
    else:   # type / type_at
        text = str(a.get("text") or "")
        if t["x"] is not None:
            _click(t["x"], t["y"])
            time.sleep(0.2)
        f = _focused()
        label = f"{f.get('name', '')} {t['names']}"
        if f.get("pw") or (t["el"] and t["el"]["pw"]):
            return {"output": "That is a password field. Stotle does not type passwords: ask the user to type it themselves.", "error": True}
        if SENSITIVE_FIELD.search(label):
            return {"output": f"“{label.strip()[:60]}” looks like a password, code, card, bank or ID field. Stotle does not fill those: "
                              "ask the user to type it themselves.", "error": True}
        if _blocked(user32.GetForegroundWindow()):
            return {"output": f"Stotle will not type there: {_blocked(user32.GetForegroundWindow())}.", "error": True}
        if a.get("clear"):
            _press("ctrl+a")
            time.sleep(0.05)
        _type(text)
        if a.get("submit"):
            time.sleep(0.1)
            _press("enter")
        time.sleep(0.15)
        f2 = _focused()
        where = f"{f.get('type', 'field')}" + (f" “{f['name']}”" if f.get("name") else "")
        if not a.get("submit") and f2.get("ct") == f.get("ct") and not f2.get("pw") and f2.get("value"):
            ok = text.strip()[:20] in f2["value"]
            note = (f"Typed into {where}; it now shows “{f2['value'][-80:]}”." if ok else
                    f"WARNING: typed into {where}, but it shows “{f2['value'][-80:]}”, not the text: check with desktop look.")
        else:
            note = f"Typed into {where}." if f else "Typed (Stotle could not tell which field has the cursor: check with desktop look)."
    return _report(before, fg_before, note)


def _desktop(a: dict) -> dict:
    action = (a.get("action") or "look").lower()
    if action == "windows":
        return {"output": _windows_text()}
    if action == "look":
        return _look(a)
    if action == "zoom":
        return _zoom(a)
    if action == "focus":
        h = _pick_window(a.get("window"))
        if not h:
            return {"output": "No such window is open.\n\n" + _windows_text(), "error": True}
        if _blocked(h):
            return {"output": f"Stotle will not work that window: {_blocked(h)}.", "error": True}
        return _look({"window": a.get("window")})
    if action == "wait":
        if not S.view:
            return {"output": "Look first (desktop look).", "error": True}
        before, fg = _small(S.view), user32.GetForegroundWindow()
        time.sleep(max(0.3, min(15.0, float(a.get("seconds") or 2))))
        return _report(before, fg, "")
    return {"output": f"Unknown desktop action {action}.", "error": True}


# ------------------------------------------------------------------------------------------
# Stop key and banner (their own threads)
# ------------------------------------------------------------------------------------------
def _hotkey_thread():
    for name, mods, vk in STOP_KEYS:   # another program may already own a combination: take the first free one
        if user32.RegisterHotKey(None, 1, mods | 0x4000, vk):
            S.stop_key = name
            break
    else:
        return
    msg = wt.MSG()
    while user32.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
        if msg.message == 0x0312:   # WM_HOTKEY
            S.stop = time.time()
            _banner("Stotle has stopped working your screen", 4)


def _how_to_stop() -> str:
    return f"{S.stop_key} to stop" if S.stop_key else "throw the mouse into the top-left corner to stop"


def _banner(text: str, secs: float):
    S.banner = (text, time.time() + secs)


def _banner_thread():
    """A small strip at the top of the main screen while Stotle works the desktop. Clicks pass through it and it is
    left out of screenshots, so it never gets in the model's way."""
    try:
        import tkinter as tk
        root = tk.Tk()
        root.overrideredirect(True)
        root.attributes("-topmost", True)
        root.attributes("-alpha", 0.93)
        lab = tk.Label(root, text="", bg="#7c6cf2", fg="white", font=("Segoe UI", 10, "bold"), padx=16, pady=5)
        lab.pack()
        root.withdraw()
        root.update_idletasks()
        hwnd = user32.GetParent(root.winfo_id()) or root.winfo_id()
        user32.SetWindowLongW(wt.HWND(hwnd), -20, user32.GetWindowLongW(wt.HWND(hwnd), -20) | 0x80000 | 0x20 | 0x80 | 0x08000000)
        user32.SetWindowDisplayAffinity(wt.HWND(hwnd), 0x11)   # not in screen captures
        state = {"shown": ""}

        def tick():
            text, until = S.banner
            if text and time.time() < until:
                if state["shown"] != text:
                    lab.config(text=text, bg="#c0392b" if "stopped" in text else "#7c6cf2")
                    root.update_idletasks()
                    root.geometry(f"+{(root.winfo_screenwidth() - root.winfo_reqwidth()) // 2}+0")
                    root.deiconify()
                    root.attributes("-topmost", True)
                    state["shown"] = text
            elif state["shown"]:
                root.withdraw()
                state["shown"] = ""
            root.after(120, tick)
        tick()
        root.mainloop()
    except Exception:
        pass


_started = False


def _start(shots: Path):
    global _started
    S.shots = shots
    if not _started:
        _started = True
        threading.Thread(target=_hotkey_thread, daemon=True, name="stotle-stopkey").start()
        threading.Thread(target=_banner_thread, daemon=True, name="stotle-banner").start()
        for _ in range(20):   # until the stop key is registered
            if S.stop_key:
                break
            time.sleep(0.02)


# ------------------------------------------------------------------------------------------
# What the server calls
# ------------------------------------------------------------------------------------------
def _run(fn, a: dict) -> dict:
    try:
        return fn(a)
    except Stopped:
        return {"output": "The user pressed the stop key: Stotle has stopped working the screen. Do not try again "
                          "in this reply; tell the user where things stand and that they can ask you to carry on.", "error": True}
    except ValueError as exc:
        return {"output": str(exc)[:1].upper() + str(exc)[1:] + ".", "error": True}
    except Exception as exc:
        return {"output": f"Desktop control failed: {type(exc).__name__}: {exc}", "error": True}


async def tool(name: str, args: dict, shots: Path) -> dict:
    _start(shots)
    loop = asyncio.get_running_loop()
    res = await loop.run_in_executor(EXEC, _run, _act if name == "desktop_act" else _desktop, dict(args or {}))
    if name == "desktop_act" and not res.get("error") and not S.told:   # once per request: how the user can stop it
        S.told = True
        res["output"] += (f"\n\n(Tell the user once, briefly: they can stop you at any moment with {S.stop_key}."
                          if S.stop_key else "\n\n(Tell the user once, briefly: they can stop you at any moment by throwing the mouse "
                          "into the top-left corner of the main screen.") + ")"
    return res


async def ask_note(args: dict) -> str | None:
    return await asyncio.get_running_loop().run_in_executor(EXEC, _note, dict(args or {}))


async def status(shots: Path) -> dict:
    await asyncio.get_running_loop().run_in_executor(None, _start, shots)
    return {"stop_key": S.stop_key, "stopped": bool(S.stop)}


def new_run():
    """A new request from the user lifts an earlier stop."""
    S.stop = 0.0
    S.told = False
