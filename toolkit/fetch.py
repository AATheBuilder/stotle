"""Fast, clean webpage text reader for Stotle (zero-bloat web browsing).

Usage:
    python fetch.py "https://example.com" [max_chars=8000] [--js]
"""
import gzip
import html.parser
import ipaddress
import re
import socket
import ssl
import sys
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
import urllib.parse
import urllib.request
import zlib

# Force IPv4 resolution so an IPv4-only VPN tunnel never hangs on IPv6 AAAA timeouts
_orig_getaddrinfo = socket.getaddrinfo
def _ipv4_getaddrinfo(host, port, family=0, type=0, proto=0, flags=0):
    return _orig_getaddrinfo(host, port, socket.AF_INET, type, proto, flags)
socket.getaddrinfo = _ipv4_getaddrinfo

try:
    import certifi
    SSL_CTX = ssl.create_default_context(cafile=certifi.where())
except Exception:
    SSL_CTX = ssl.create_default_context()

DEFAULT_UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/134.0.0.0 Safari/537.36"
)

BROWSER_HEADERS = {
    "User-Agent": DEFAULT_UA,
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8",
    "Accept-Language": "en-US,en;q=0.9",
    "Accept-Encoding": "gzip, deflate",
    "Upgrade-Insecure-Requests": "1",
    "Sec-Fetch-Dest": "document",
    "Sec-Fetch-Mode": "navigate",
    "Sec-Fetch-Site": "none",
    "Sec-Fetch-User": "?1",
    "DNT": "1",
}


SKIP_TAGS = {"script", "style", "noscript", "svg", "nav", "footer", "aside", "iframe", "template"}
BLOCK_TAGS = {"p", "div", "section", "article", "h1", "h2", "h3", "h4", "h5", "h6", "li", "tr", "br", "blockquote", "pre"}
INLINE_SEP_TAGS = {"a", "span", "button", "td", "th", "label"}


class ReadableExtractor(html.parser.HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.skip_depth = 0
        self.in_title = False
        self.title = ""
        self.meta: dict[str, str] = {}
        self.parts: list[str] = []

    def handle_starttag(self, tag: str, attrs) -> None:
        t = tag.lower()
        if t == "meta":
            ad = {(k or "").lower(): (v or "") for k, v in attrs}
            key = (ad.get("property") or ad.get("name") or "").lower().strip()
            val = " ".join(ad.get("content", "").split()).strip()
            if key and val and key not in self.meta:
                self.meta[key] = val
            return
        if t in SKIP_TAGS:
            self.skip_depth += 1
        elif t == "title":
            self.in_title = True
        elif self.skip_depth == 0:
            if t in BLOCK_TAGS:
                self.parts.append("\n")
            elif t in INLINE_SEP_TAGS:
                self.parts.append(" ")

    def handle_endtag(self, tag: str) -> None:
        t = tag.lower()
        if t in SKIP_TAGS and self.skip_depth > 0:
            self.skip_depth -= 1
        elif t == "title":
            self.in_title = False
        elif self.skip_depth == 0:
            if t in BLOCK_TAGS:
                self.parts.append("\n")
            elif t in INLINE_SEP_TAGS:
                self.parts.append(" ")

    def handle_data(self, data: str) -> None:
        if self.in_title:
            self.title += data
        elif self.skip_depth == 0:
            self.parts.append(data)


def normalize_input_url(raw_url: str) -> str:
    u = (raw_url or "").strip()
    # Strip literal outer quotes left untouched by Windows cmd.exe
    while len(u) >= 2 and ((u[0] == "'" and u[-1] == "'") or (u[0] == '"' and u[-1] == '"')):
        u = u[1:-1].strip()
    if u and "://" not in u and "." in u.split("/")[0]:
        u = "https://" + u
    return u


def is_safe_public_url(url: str) -> tuple[bool, str]:
    parsed = urllib.parse.urlparse(url)
    if parsed.scheme not in ("http", "https") or not parsed.hostname:
        return False, "Only http:// and https:// URLs are supported."
    host = parsed.hostname.lower()
    if host in ("localhost", "host.docker.internal") or host.endswith(".local"):
        return False, "Local/internal hostnames are blocked."
    try:
        infos = socket.getaddrinfo(host, parsed.port or (443 if parsed.scheme == "https" else 80))
        for info in infos:
            ip = ipaddress.ip_address(info[4][0])
            if ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved or ip.is_multicast:
                return False, f"Private/local IP blocked ({ip})."
    except Exception as e:
        return False, f"DNS resolution failed: {e}"
    return True, ""


def extract_text(raw_html: str) -> tuple[str, str, str]:
    parser = ReadableExtractor()
    parser.feed(raw_html)
    title = " ".join(parser.title.split()).strip() or parser.meta.get("og:title", "")
    description = (
        parser.meta.get("og:description")
        or parser.meta.get("description")
        or parser.meta.get("twitter:description")
        or ""
    )
    raw = "".join(parser.parts)
    lines = [" ".join(ln.split()) for ln in raw.splitlines()]
    cleaned = "\n".join(ln for ln in lines if ln)
    cleaned = re.sub(r"\n{3,}", "\n\n", cleaned).strip()
    return title, description, cleaned


def fetch_http(url: str) -> str:
    req = urllib.request.Request(url, headers=BROWSER_HEADERS)
    with urllib.request.urlopen(req, timeout=10, context=SSL_CTX) as resp:
        ctype = resp.headers.get("Content-Type", "")
        cenc = (resp.headers.get("Content-Encoding") or "").lower()
        raw = resp.read(2_500_000)
        if "gzip" in cenc:
            raw = gzip.decompress(raw)
        elif "deflate" in cenc:
            raw = zlib.decompress(raw, -zlib.MAX_WBITS if raw[:1] != b"\x78" else zlib.MAX_WBITS)
        enc = resp.headers.get_content_charset() or "utf-8"
        text = raw.decode(enc, errors="replace")
        if "text/plain" in ctype or "application/json" in ctype:
            return f"<pre>{text}</pre>"
        return text


def fetch_playwright(url: str) -> str:
    from playwright.sync_api import sync_playwright

    with sync_playwright() as p:
        browser = p.chromium.launch()
        context = browser.new_context(
            user_agent=DEFAULT_UA,
            locale="en-US",
            viewport={"width": 1280, "height": 800},
            extra_http_headers={
                "Accept-Language": "en-US,en;q=0.9",
                "DNT": "1",
            },
        )
        page = context.new_page()
        page.goto(url, wait_until="domcontentloaded", timeout=12000)
        page.wait_for_timeout(1200)
        content = page.content()
        context.close()
        browser.close()
        return content


def main() -> None:
    args = [a for a in sys.argv[1:] if a != "--js"]
    use_js = "--js" in sys.argv[1:]
    if not args:
        print('Usage: python fetch.py "https://example.com" [max_chars=8000] [--js]', file=sys.stderr)
        sys.exit(2)

    url = normalize_input_url(args[0])
    max_chars = int(args[1]) if len(args) > 1 and args[1].isdigit() else 8000

    ok, reason = is_safe_public_url(url)
    if not ok:
        print(f"Blocked: {reason}", file=sys.stderr)
        sys.exit(1)

    title, description, text = "", "", ""
    try:
        if not use_js:
            try:
                raw_html = fetch_http(url)
                title, description, text = extract_text(raw_html)
            except Exception:
                raw_html = ""
        if use_js or (len(text) < 250 and not description):
            raw_html = fetch_playwright(url)
            title2, desc2, text2 = extract_text(raw_html)
            title = title2 or title
            description = desc2 or description
            if len(text2) >= len(text):
                text = text2
    except Exception as e:
        if not (title or description or text):
            print(f"Fetch error: {e}", file=sys.stderr)
            sys.exit(1)

    truncated = len(text) > max_chars
    out = text[:max_chars]
    if title:
        print(f"TITLE: {title}")
    print(f"URL: {url}")
    if description:
        print(f"DESCRIPTION: {description}")
    print("---")
    print(out)
    if truncated:
        print(f"\n[Truncated at {max_chars} chars of {len(text)} total]")


if __name__ == "__main__":
    main()
