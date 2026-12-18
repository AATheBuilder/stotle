"""Fast multi-engine web search CLI for Stotle (SearXNG + optional Brave/Serper APIs).

Usage:
    python search.py "your search query" [max_results=8] [--engines=google cse,duckduckgo] [--lang=en-US]

Optional zero-block official API keys (via env vars or search_keys.json):
    BRAVE_API_KEY   - Official Brave Search API (https://api.search.brave.com)
    SERPER_API_KEY  - Official Google Search via Serper.dev (https://google.serper.dev)
"""
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import socket
import sys
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
import urllib.parse
import urllib.request

# Force IPv4 resolution so an IPv4-only VPN tunnel never hangs on IPv6 AAAA timeouts
_orig_getaddrinfo = socket.getaddrinfo
def _ipv4_getaddrinfo(host, port, family=0, type=0, proto=0, flags=0):
    return _orig_getaddrinfo(host, port, socket.AF_INET, type, proto, flags)
socket.getaddrinfo = _ipv4_getaddrinfo

SEARXNG_URL = os.environ.get("SEARXNG_URL", "http://127.0.0.1:8888/search")
KEYS_FILE = Path(__file__).resolve().parent / "search_keys.json"


def load_api_keys() -> dict[str, str]:
    keys = {
        "BRAVE_API_KEY": os.environ.get("BRAVE_API_KEY", "").strip(),
        "SERPER_API_KEY": os.environ.get("SERPER_API_KEY", "").strip(),
    }
    if KEYS_FILE.exists():
        try:
            cfg = json.loads(KEYS_FILE.read_text(encoding="utf-8"))
            for k in ("BRAVE_API_KEY", "SERPER_API_KEY"):
                if not keys[k] and isinstance(cfg.get(k), str):
                    keys[k] = cfg[k].strip()
        except Exception:
            pass
    return keys


def clean_cmd_query(tokens: list[str]) -> str:
    q = " ".join(tokens).strip()
    # Strip literal single quotes left untouched by Windows cmd.exe
    if len(q) >= 2 and q[0] == "'" and q[-1] == "'":
        q = q[1:-1].strip()
    return q


def normalize_url(url: str) -> str:
    u = (url or "").strip()
    if not u:
        return ""
    parsed = urllib.parse.urlparse(u)
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        return ""
    return u


def canonical_key(url: str) -> str:
    p = urllib.parse.urlparse(url)
    host = p.netloc.lower().removeprefix("www.")
    path = p.path.rstrip("/")
    return f"{host}{path}?{p.query}" if p.query else f"{host}{path}"


def query_searxng(query: str, lang: str, engines: str) -> tuple[list[dict], list]:
    params = {
        "q": query,
        "format": "json",
        "language": lang,
        "safesearch": "0",
    }
    if engines:
        params["engines"] = engines
    url = f"{SEARXNG_URL}?{urllib.parse.urlencode(params)}"
    req = urllib.request.Request(url, headers={"User-Agent": "Stotle/2.0"})
    with urllib.request.urlopen(req, timeout=12) as resp:
        data = json.loads(resp.read().decode("utf-8", errors="replace"))

    items: list[dict] = []
    for r in data.get("results", []):
        link = normalize_url(r.get("url") or "")
        if not link:
            continue
        engs = r.get("engines") or ([r["engine"]] if r.get("engine") else ["searxng"])
        items.append({
            "title": " ".join((r.get("title") or "").split()),
            "url": link,
            "snippet": " ".join((r.get("content") or "").split()),
            "engines": list(engs),
        })
    return items, data.get("unresponsive_engines", [])


def query_brave_api(query: str, api_key: str, count: int = 10) -> list[dict]:
    params = urllib.parse.urlencode({"q": query, "count": min(max(count, 1), 20)})
    req = urllib.request.Request(
        f"https://api.search.brave.com/res/v1/web/search?{params}",
        headers={
            "Accept": "application/json",
            "X-Subscription-Token": api_key,
            "User-Agent": "Stotle/2.0",
        },
    )
    with urllib.request.urlopen(req, timeout=10) as resp:
        data = json.loads(resp.read().decode("utf-8", errors="replace"))
    out: list[dict] = []
    for r in data.get("web", {}).get("results", []):
        link = normalize_url(r.get("url") or "")
        if link:
            out.append({
                "title": " ".join((r.get("title") or "").split()),
                "url": link,
                "snippet": " ".join((r.get("description") or "").split()),
                "engines": ["brave-api"],
            })
    return out


def query_serper_api(query: str, api_key: str, count: int = 10) -> list[dict]:
    payload = json.dumps({"q": query, "num": min(max(count, 1), 20)}).encode("utf-8")
    req = urllib.request.Request(
        "https://google.serper.dev/search",
        data=payload,
        method="POST",
        headers={
            "X-API-KEY": api_key,
            "Content-Type": "application/json",
            "User-Agent": "Stotle/2.0",
        },
    )
    with urllib.request.urlopen(req, timeout=10) as resp:
        data = json.loads(resp.read().decode("utf-8", errors="replace"))
    out: list[dict] = []
    for r in data.get("organic", []):
        link = normalize_url(r.get("link") or "")
        if link:
            out.append({
                "title": " ".join((r.get("title") or "").split()),
                "url": link,
                "snippet": " ".join((r.get("snippet") or "").split()),
                "engines": ["google-serper"],
            })
    return out


def query_ddgs_fallback(query: str, lang: str, count: int = 10) -> list[dict]:
    """Zero-Docker automatic fallback via ddgs when local SearXNG (:8888) is offline."""
    from ddgs import DDGS

    # Convert 'en-US' -> 'us-en' for DDGS region format (or default 'wt-wt')
    parts = (lang or "").lower().split("-")
    region = f"{parts[1]}-{parts[0]}" if len(parts) == 2 and len(parts[0]) == 2 and len(parts[1]) == 2 else "wt-wt"
    out: list[dict] = []
    with DDGS() as ddgs:
        for r in ddgs.text(query, region=region, safesearch="off", max_results=min(max(count, 1), 25)):
            link = normalize_url(r.get("href") or r.get("url") or "")
            if link:
                out.append({
                    "title": " ".join((r.get("title") or "").split()),
                    "url": link,
                    "snippet": " ".join((r.get("body") or r.get("snippet") or "").split()),
                    "engines": ["ddgs"],
                })
    return out


def parse_args(argv: list[str]) -> tuple[str, int, str, str]:
    lang = "en-US"
    engines = ""
    limit = 8
    positional: list[str] = []
    i = 0
    while i < len(argv):
        arg = argv[i]
        if arg.startswith("--lang="):
            lang = arg.split("=", 1)[1].strip() or "en-US"
        elif arg.startswith("--engines="):
            engines = arg.split("=", 1)[1].strip()
        elif arg.startswith(("--max=", "--limit=")):
            v = arg.split("=", 1)[1].strip("'\"")
            if v.isdigit():
                limit = min(max(int(v), 1), 50)
        elif arg in ("--max", "--limit", "-n") and i + 1 < len(argv) and argv[i + 1].strip("'\"").isdigit():
            limit = min(max(int(argv[i + 1].strip("'\"")), 1), 50)
            i += 1
        else:
            positional.append(arg)
        i += 1

    if not positional:
        return "", limit, lang, engines

    if len(positional) >= 2 and positional[-1].strip("'\"").isdigit():
        val = int(positional[-1].strip("'\""))
        if 1 <= val <= 50:
            limit = val
            positional = positional[:-1]

    return clean_cmd_query(positional), limit, lang, engines


def main() -> None:
    query, limit, lang, engines = parse_args(sys.argv[1:])
    if not query:
        print('Usage: python search.py "query" [limit=8] [--engines=...] [--lang=en-US]', file=sys.stderr)
        sys.exit(2)

    keys = load_api_keys()
    merged: list[dict] = []
    seen: dict[str, dict] = {}
    errors: list[str] = []
    unresponsive: list = []

    def add_items(items: list[dict]) -> None:
        for it in items:
            ck = canonical_key(it["url"])
            if ck in seen:
                for e in it["engines"]:
                    if e not in seen[ck]["engines"]:
                        seen[ck]["engines"].append(e)
                if not seen[ck]["snippet"] and it["snippet"]:
                    seen[ck]["snippet"] = it["snippet"]
            else:
                seen[ck] = it
                merged.append(it)

    with ThreadPoolExecutor(max_workers=3) as pool:
        futs = {}
        if keys["SERPER_API_KEY"] and (not engines or "google" in engines):
            futs["serper"] = pool.submit(query_serper_api, query, keys["SERPER_API_KEY"], limit)
        if keys["BRAVE_API_KEY"] and (not engines or "brave" in engines):
            futs["brave"] = pool.submit(query_brave_api, query, keys["BRAVE_API_KEY"], limit)
        futs["searxng"] = pool.submit(query_searxng, query, lang, engines)

        for name in ("serper", "brave", "searxng"):
            if name not in futs:
                continue
            try:
                res = futs[name].result()
                if name == "searxng":
                    items, unresponsive = res
                    add_items(items)
                else:
                    add_items(res)
            except Exception as e:
                errors.append(f"{name}: {e}")

    # Retry once without strict outer quotes if exact-phrase search returned 0 hits
    if not merged and len(query) > 2 and query.startswith('"') and query.endswith('"'):
        fallback_q = query[1:-1].strip()
        try:
            items, unresponsive = query_searxng(fallback_q, lang, engines)
            add_items(items)
            if merged:
                print(f'[Note: 0 exact-phrase hits for {query}; showing matches for {fallback_q}]')
        except Exception as e:
            errors.append(f"searxng-fallback: {e}")

    # Automatic zero-Docker DDGS fallback when SearXNG (:8888) is offline or returns 0 hits
    if not merged:
        q_clean = query[1:-1].strip() if (len(query) > 2 and query.startswith('"') and query.endswith('"')) else query
        try:
            add_items(query_ddgs_fallback(q_clean, lang, limit))
        except Exception as e:
            errors.append(f"ddgs-fallback: {e}")

    if not merged:
        if errors:
            print(f"Search error: {'; '.join(errors)}", file=sys.stderr)
            sys.exit(1)
        msg = "No results found."
        if unresponsive:
            msg += f" (Upstream engine notices: {unresponsive})"
        print(msg)
        return

    for i, r in enumerate(merged[:limit], 1):
        title = r["title"] or "(Untitled)"
        link = r["url"]
        src = ", ".join(r["engines"])
        snippet = r["snippet"][:260]
        print(f"{i}. {title} [{src}]\n   {link}\n   {snippet}")


if __name__ == "__main__":
    main()
