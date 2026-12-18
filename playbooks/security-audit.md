# Cybersecurity, Authorized Pentesting & AppSec Playbook

For incident response, log triage, hardening and detection rules use `playbooks/blue-team.md` instead.

Use this playbook for **authorized penetration testing, web/API security assessments, source-code SAST/logic audits, cloud/network hardening, CVE triage, and executive pentest reporting**. Only test targets the user owns or has explicit written authorization to assess.

---

## 1. Pre-Installed Security & Recon CLI Stack
Always start with real tool output before hypothesizing:
- **Source Code SAST + Secrets + Vulnerable Dependencies + Docker/IaC (offline):**
  `python scan_code.py <file_or_folder>` (semgrep, bandit, gitleaks, trivy; add `--deps-online` for an extra OSV.dev check)
- **CVE / ATT&CK / CWE reference (offline):** `python seclookup.py CVE-2024-3400` | `T1190` | `CWE-89` | `kev <vendor>`
- **Passive Web / TLS / Header / Cookie / CORS / Exposure Audit:**
  `python audit_site.py "https://target.example"`
- **OSINT & CVE / Advisory Verification:**
  `python search.py "<CVE-ID or software version exploit/advisory>" 8`
  `python fetch.py "<official advisory or NVD URL>" 8000`
- **Active recon (ports, banners, TLS, HTTP surface):**
  `python recon.py <host> [--ports 1-1024,3306,3389,8080] [--timeout 2] [--paths /admin,.git/config,/openapi.json]`
- **DFIR timeline (merge many log sources into one sorted UTC timeline):**
  `python timeline.py <log1> <log2> ... [--since 2026-12-01] [--until 2026-12-15] [--filter "<regex>"]` — handles syslog, JSON-lines, CSV; normalises timezones; keeps unparseable lines in a separate section.
- **STRIDE threat model for a component or flow:**
  `python threatmodel.py "<component>" [--trust-boundary "user->api"] [--data "<sensitive data>"]` — STRIDE table per element plus a prioritised top-5 list.
- **Persistent project baselines (stack, hardening status, past findings):**
  `python memory.py add "security:<project>" "<text>"` / `get` / `list` / `delete` — stored in toolkit/memory.json; use `get` at the start of every follow-up engagement on the same project.
- **Installed Python Security Libraries (write targeted `.py` scripts via `write_file`):**
  - `httpx` / `requests` (HTTP verb tampering, auth bypass checks, CORS origin reflection, header/cookie inspection, rate-limit probing)
  - `dns.resolver` (`dnspython` — `A`, `AAAA`, `MX`, `TXT` SPF/DMARC, `NS`, `CNAME` subdomain takeover checks)
  - `whois` (domain registrar, expiry, nameserver attribution)
  - `ssl` / `socket` / `cryptography` (TLS version, cipher suites, cert SANs/expiry, JWT structure & algorithm checks)
  - `bs4` (endpoint/form/hidden-input/JS-bundle extraction)

---

## 2. Five-Phase Authorized Pentesting & Audit Methodology
Work systematically through each phase—never jump straight to generic advice:

### Phase 1 — Scope & Attack Surface Mapping
1. Enumerate exposed surface: subdomains/DNS records (`TXT`/SPF/DMARC/DKIM, dangling `CNAME`), TLS SANs, HTTP response headers (`Server`, `X-Powered-By`, `CSP`, `HSTS`), `/robots.txt`, `/sitemap.xml`, `/.well-known/security.txt`, OpenAPI/Swagger (`/openapi.json`, `/docs`, `/graphql`), and client JS bundles for hardcoded API routes or keys.
2. Map trust boundaries: unauthenticated → standard user → privileged/admin → internal services/metadata (`169.254.169.254`).
3. Fingerprint the actual environment first (OS versions, running services, what logs exist) with `python recon.py <host>` for live targets and quick reads of config files for source targets; adapt every later checklist to what is really there instead of pasting generic lists.
4. Run `python threatmodel.py "<component>"` on the highest-risk component so audit findings tie back to a model, not just scanner output.

### Phase 2 — Automated Triage
1. Run `python scan_code.py <target>` (if source is available) and/or `python audit_site.py "<url>"` (if live authorized target).
2. Deduplicate findings and eliminate false positives by checking actual reachability and context.

### Phase 3 — Deep Manual Logic & OWASP Top 10 / API Top 10 Audit
Inspect auth, session, database, file-handling, and business-logic paths for high-impact flaws automated scanners miss:
- **Broken Access Control & IDOR (API1 / A01):** Can User A read/modify/delete User B's object ID (`/api/orders/1042` → `/api/orders/1041`)? Are admin routes gated server-side on role/ownership, not just hidden in UI?
- **Auth & Session Flaws (A07):** JWT `alg: none` or weak HMAC secret, missing `exp`/`aud`/`iss` validation, session fixation, missing `HttpOnly`/`Secure`/`SameSite`, password-reset token predictability, missing brute-force/OTP rate limits.
- **Injection (A03):** Unparameterized SQL (`f"SELECT ... {x}"`), OS command injection (`shell=True`, unsanitized subprocess args), SSTI (`render_template_string`), NoSQL operator injection (`$ne`, `$gt`), GraphQL introspection/batching abuse.
- **SSRF & Path Traversal (A10 / A01):** User-supplied URLs fetched server-side without private-IP/DNS-rebinding blocklists; user-supplied filenames joined without `Path.resolve()` containment check (`../../etc/passwd` or `..\`).
- **CORS, CSRF & XSS (A05 / A03):** `Access-Control-Allow-Origin` reflecting arbitrary `Origin` with `Allow-Credentials: true`; state-changing endpoints lacking CSRF protection; `innerHTML` / `dangerouslySetInnerHTML` / unescaped Markdown sinks.
- **Mass Assignment & Business Logic (API3 / API6):** Passing extra JSON fields (`{"role": "admin", "balance": 99999, "is_verified": true}`) into ORM `.update(**body)`; negative quantities, coupon/race-condition double-spend (TOCTOU).
- **Secrets & Supply Chain (A02 / A06):** Hardcoded API keys/tokens in `.env`/JS/git history, outdated packages with known CVEs.

### Phase 4 — Verification & CVSS v3.1 Triage
For EVERY finding, classify strictly by real exploitability (never inflate severity):
- **CRITICAL (9.0–10.0):** Unauthenticated RCE, SQLi dumping DB, full auth bypass, exposed root cloud credentials.
- **HIGH (7.0–8.9):** Authenticated RCE/IDOR exposing all user data, SSRF to internal metadata, stored XSS on admin panel, account takeover.
- **MEDIUM (4.0–6.9):** Reflected XSS, CSRF on non-critical state, overly permissive CORS without credentials, missing rate limiting on login.
- **LOW / INFO (0.1–3.9):** Missing hardening headers (`CSP`, `Referrer-Policy`), version disclosure, verbose stack traces.

### Phase 5 — Actionable Remediation & Deliverables
1. **In Chat:** Lead with an **Executive Risk Summary** (Overall Risk Rating + Top 3 Fix-First Priorities), followed by a compact **Findings Table** (`Severity | CWE / OWASP | Location | Fix Summary`) and **minimal copy-paste patched code snippets** for each High/Critical finding.
2. **Shareable Executive Pentest Report (when requested):** Build a clean print-styled HTML report (`pentest_report.html` with severity badges, CVSS breakdown, evidence blocks, and remediation roadmap) and export via `python export_pdf.py pentest_report.html pentest_report.pdf A4`, linking both `[Open Preview](/gen/pentest_report.html)` and `[Download PDF Report](/gen/pentest_report.pdf)`.
3. **Knowledge Persistence:** Save recurring stack vulnerabilities or target architecture baselines with `python memory.py add "security:<project>" "<key findings & hardening status>"`; retrieve them with `python memory.py get "security:<project>"` at the start of follow-up work.

## Learned Rules (From Past Work)
- Always fingerprint the real environment before writing hardening or audit checklists: run `recon.py` on live targets, read actual config files for source targets, and tailor every recommendation to the stack that is really deployed.
- For multi-source incidents, build the timeline with `timeline.py` first (it normalises timezones and flags unparseable lines) before hypothesising; a sorted UTC timeline is the backbone of every IR conclusion.
- Keep a persistent baseline per project with `memory.py add/get "security:<project>"` so follow-up engagements start from known stack and prior findings instead of re-deriving everything.
