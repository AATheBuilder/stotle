"""Passive, defensive OWASP web security posture checker (Mozilla Observatory / securityheaders style).

Performs strictly non-intrusive checks on a single public URL:
  1. TLS version & certificate expiry / issuer
  2. HTTP -> HTTPS redirect enforcement
  3. OWASP security headers (HSTS, CSP, X-Frame-Options, X-Content-Type-Options, Referrer-Policy, Permissions-Policy, COOP)
  4. Server banner & permissive CORS exposure
  5. Set-Cookie flags (Secure, HttpOnly, SameSite)
  6. Landing-page HTML hygiene (mixed content, external scripts without SRI, accidental exposed API keys in HTML)
  7. Standard /.well-known/security.txt presence (RFC 9116)

Usage:
    python audit_site.py "https://example.com"
"""
import datetime
import gzip
import ipaddress
import re
import socket
import ssl
import sys
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
import urllib.error
import urllib.parse
import urllib.request
import zlib

try:
    import certifi
    SSL_CTX = ssl.create_default_context(cafile=certifi.where())
except Exception:
    SSL_CTX = ssl.create_default_context()

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/134.0.0.0 Safari/537.36",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "en-US,en;q=0.9",
    "Accept-Encoding": "gzip, deflate",
}

SECRET_RX = re.compile(
    r"\b(?:sk-[A-Za-z0-9_-]{20,}|sk-proj-[A-Za-z0-9_-]{20,}|AKIA[0-9A-Z]{16}|ghp_[A-Za-z0-9]{30,}|AIza[0-9A-Za-z_-]{35}|sk_live_[0-9a-zA-Z]{20,})\b"
)


def validate_public_url(url: str) -> tuple[bool, str, urllib.parse.ParseResult | None]:
    if not re.match(r"^https?://", url, re.I):
        url = "https://" + url
    parsed = urllib.parse.urlparse(url)
    if parsed.scheme not in ("http", "https") or not parsed.hostname:
        return False, "Invalid URL.", None
    host = parsed.hostname.lower()
    if host in ("localhost", "host.docker.internal") or host.endswith(".local"):
        return False, "Local/internal hostnames are blocked.", None
    try:
        infos = socket.getaddrinfo(host, parsed.port or (443 if parsed.scheme == "https" else 80))
        for info in infos:
            ip = ipaddress.ip_address(info[4][0])
            if ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved or ip.is_multicast:
                return False, f"Private/local IP blocked ({ip}).", None
    except Exception as e:
        return False, f"DNS resolution failed: {e}", None
    return True, url, parsed


def check_tls(host: str, port: int = 443) -> dict:
    try:
        with socket.create_connection((host, port), timeout=6) as sock:
            with SSL_CTX.wrap_socket(sock, server_hostname=host) as ssock:
                cert = ssock.getpeercert()
                proto = ssock.version()
                not_after = cert.get("notAfter", "")
                days_left = None
                if not_after:
                    exp = datetime.datetime.strptime(not_after, "%b %d %H:%M:%S %Y %Z").replace(tzinfo=datetime.timezone.utc)
                    days_left = (exp - datetime.datetime.now(datetime.timezone.utc)).days
                issuer = dict(x[0] for x in cert.get("issuer", ())).get("organizationName", "Unknown")
                return {"ok": True, "protocol": proto, "issuer": issuer, "expires": not_after, "days_left": days_left}
    except Exception as e:
        return {"ok": False, "error": str(e)}


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def check_http_redirect(host: str) -> str:
    opener = urllib.request.build_opener(NoRedirect)
    try:
        req = urllib.request.Request(f"http://{host}/", headers=HEADERS)
        opener.open(req, timeout=6)
        return "FAIL: HTTP (:80) served 200 without redirecting to HTTPS"
    except urllib.error.HTTPError as e:
        loc = e.headers.get("Location", "")
        if e.code in (301, 302, 307, 308) and loc.lower().startswith("https://"):
            return f"PASS: HTTP {e.code} -> {loc}"
        return f"INFO: HTTP {e.code} (Location: {loc or 'none'})"
    except Exception as e:
        return f"INFO: Port 80 unreachable/closed ({type(e).__name__})"


def fetch_page(url: str) -> tuple[int, str, dict, list[str], str]:
    req = urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(req, timeout=10, context=SSL_CTX) as resp:
        status = resp.status
        final_url = resp.geturl()
        hdrs = {k.lower(): v for k, v in resp.headers.items()}
        cookies = resp.headers.get_all("Set-Cookie") or []
        raw = resp.read(1_500_000)
        cenc = hdrs.get("content-encoding", "").lower()
        if "gzip" in cenc:
            raw = gzip.decompress(raw)
        elif "deflate" in cenc:
            raw = zlib.decompress(raw, -zlib.MAX_WBITS if raw[:1] != b"\x78" else zlib.MAX_WBITS)
        enc = resp.headers.get_content_charset() or "utf-8"
        body = raw.decode(enc, errors="replace")
        return status, final_url, hdrs, cookies, body


def check_security_txt(scheme: str, netloc: str) -> str:
    url = f"{scheme}://{netloc}/.well-known/security.txt"
    try:
        req = urllib.request.Request(url, headers=HEADERS)
        with urllib.request.urlopen(req, timeout=5, context=SSL_CTX) as resp:
            ctype = (resp.headers.get("Content-Type") or "").lower()
            if resp.status == 200 and "text/plain" in ctype:
                return f"PRESENT ({url})"
            return f"NOT STANDARD (HTTP {resp.status}, {ctype})"
    except urllib.error.HTTPError as e:
        return f"MISSING (HTTP {e.code})"
    except Exception:
        return "UNAVAILABLE"


def main() -> None:
    if len(sys.argv) < 2:
        print('Usage: python audit_site.py "https://example.com"', file=sys.stderr)
        sys.exit(2)

    ok, clean_url, parsed = validate_public_url(sys.argv[1])
    if not ok or not parsed:
        print(f"Blocked: {clean_url}", file=sys.stderr)
        sys.exit(1)

    host = parsed.hostname
    port = parsed.port or (443 if parsed.scheme == "https" else 80)

    print(f"=== Passive OWASP Security Posture Audit: {clean_url} ===")

    # 1. TLS
    if parsed.scheme == "https":
        tls = check_tls(host, port)
        if tls["ok"]:
            warn = ""
            if tls["days_left"] is not None and tls["days_left"] < 21:
                warn = " [WARN: expiring soon!]"
            if tls["protocol"] in ("TLSv1", "TLSv1.1"):
                warn += " [HIGH: deprecated TLS version!]"
            print(f"\n[TLS] {tls['protocol']} | Issuer: {tls['issuer']} | Expires: {tls['expires']} ({tls['days_left']}d left){warn}")
        else:
            print(f"\n[TLS] FAIL: {tls['error']}")
    else:
        print("\n[TLS] HIGH: Target URL uses plaintext HTTP instead of HTTPS.")

    # 2. HTTP -> HTTPS redirect
    print(f"[HTTPS Redirect] {check_http_redirect(host)}")

    # 3. Main response headers, cookies, HTML hygiene
    try:
        status, final_url, hdrs, cookies, body = fetch_page(clean_url)
    except urllib.error.HTTPError as e:
        print(f"\n[HTTP] Returned status {e.code}: {e.reason}")
        hdrs = {k.lower(): v for k, v in (e.headers.items() if e.headers else [])}
        cookies = e.headers.get_all("Set-Cookie") if e.headers else []
        final_url = clean_url
        body = ""
        status = e.code
    except Exception as e:
        print(f"\n[HTTP] Fetch failed: {e}", file=sys.stderr)
        sys.exit(1)

    print(f"[HTTP] Status {status} | Final URL: {final_url}")

    print("\n=== OWASP Security Headers ===")
    sec_headers = [
        ("strict-transport-security", "HIGH", "HSTS (forces HTTPS)"),
        ("content-security-policy", "HIGH", "CSP (mitigates XSS/injection)"),
        ("x-content-type-options", "MEDIUM", "Prevents MIME sniffing (nosniff)"),
        ("x-frame-options", "MEDIUM", "Clickjacking protection (or CSP frame-ancestors)"),
        ("referrer-policy", "LOW", "Controls Referer leakage"),
        ("permissions-policy", "LOW", "Restricts browser APIs"),
        ("cross-origin-opener-policy", "LOW", "COOP isolation"),
    ]
    for h, sev, desc in sec_headers:
        val = hdrs.get(h)
        if val:
            short = val if len(val) <= 110 else val[:107] + "..."
            note = ""
            if h == "content-security-policy" and ("'unsafe-inline'" in val or "'unsafe-eval'" in val):
                note = " [NOTE: allows unsafe-inline/unsafe-eval]"
            print(f"  [PASS] {h}: {short}{note}")
        else:
            if h == "x-frame-options" and "frame-ancestors" in hdrs.get("content-security-policy", "").lower():
                print(f"  [PASS] {h}: covered by CSP frame-ancestors")
            else:
                print(f"  [MISS/{sev}] {h} — {desc}")

    # Banner & CORS checks
    print("\n=== Server Exposure & CORS ===")
    for banner in ("server", "x-powered-by", "x-aspnet-version"):
        if banner in hdrs:
            print(f"  [INFO] {banner}: {hdrs[banner]}")
    acao = hdrs.get("access-control-allow-origin")
    acac = hdrs.get("access-control-allow-credentials")
    if acao:
        flag = " [WARN: wildcard CORS]" if acao.strip() == "*" else ""
        if acao.strip() == "*" and (acac or "").lower() == "true":
            flag = " [HIGH: wildcard CORS with credentials!]"
        print(f"  [CORS] access-control-allow-origin: {acao}{flag}")
    else:
        print("  [PASS] No permissive CORS header on document response.")

    # Cookies
    print("\n=== Cookies ===")
    if not cookies:
        print("  No Set-Cookie headers on initial response.")
    else:
        for c in cookies:
            name = c.split("=", 1)[0].strip()
            low = c.lower()
            missing = [f for f in ("secure", "httponly", "samesite") if f not in low]
            if missing:
                print(f"  [WARN] Cookie '{name}' missing flags: {', '.join(missing)}")
            else:
                print(f"  [PASS] Cookie '{name}' has Secure, HttpOnly, SameSite")

    # Client-side HTML hygiene
    if body:
        print("\n=== Landing Page HTML Hygiene ===")
        mixed = re.findall(r"""(?:src|href)\s*=\s*['"](http://[^'"]+)['"]""", body, re.I)
        mixed_assets = [u for u in mixed if any(u.lower().endswith(ext) or ".js" in u.lower() or ".css" in u.lower() for ext in (".js", ".css", ".png", ".jpg", ".svg"))]
        if parsed.scheme == "https" and mixed_assets:
            print(f"  [MEDIUM] Mixed-content http:// assets ({len(mixed_assets)}): {mixed_assets[:3]}")
        else:
            print("  [PASS] No mixed-content http:// script/style/image assets found.")

        ext_scripts = re.findall(r"""<script\b[^>]*\bsrc\s*=\s*['"]https?://[^'"]+['"][^>]*>""", body, re.I)
        no_sri = [s for s in ext_scripts if "integrity=" not in s.lower()]
        if no_sri:
            print(f"  [LOW] {len(no_sri)}/{len(ext_scripts)} external <script> tag(s) without Subresource Integrity (integrity=).")

        secrets = SECRET_RX.findall(body)
        if secrets:
            print(f"  [CRITICAL] Possible hardcoded API key/token pattern detected in public HTML ({len(secrets)} match(es), redacted)!")
        else:
            print("  [PASS] No common hardcoded API key patterns detected in landing HTML.")

    fp = urllib.parse.urlparse(final_url)
    print(f"\n[security.txt] {check_security_txt(fp.scheme, fp.netloc)}")


if __name__ == "__main__":
    main()
