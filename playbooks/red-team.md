# Red Team Playbook: Penetration Testing, Exploitation, Post-Exploitation & Lateral Movement

Offensive work on systems the user owns or has written authorization to test. Everything below runs offline unless noted.

## Tools (run with exec_shell_command, from the working folder)
- `python seclookup.py CVE-2024-3400` : is it in CISA KEV? vendor, required action, ransomware use
- `python seclookup.py kev <vendor or product>` : recent exploited CVEs for a product
- `python seclookup.py T1003.001` : ATT&CK technique: tactics, platforms, mitigations (M-ids), detection strategy, groups
- `python seclookup.py attack "<behaviour>"` : map an observed behaviour to technique IDs
- `python seclookup.py CWE-89` / `cwe "<keyword>"` : weakness definition + mitigations
- `python scan_code.py <path>` : semgrep + bandit + gitleaks + trivy (deps, Dockerfile, Terraform, K8s)
- `python audit_site.py "https://target.example"` : passive web/TLS/header/cookie/CORS/exposure audit
- `python recon.py <host> [--ports ...] [--timeout 2] [--paths /admin,.git/config,/openapi.json]` : fast TCP port scan + banner grab + TLS cert details + HTTP surface probe (stdlib + httpx, no nmap needed)
- `python timeline.py <log1> <log2> ...` : merge multi-source logs into one sorted UTC timeline (useful for post-exploitation tracing and blue-team handoff)
- `python memory.py add/get/list "security:<target>"` : persistent baselines per target (services found, credentials harvested, paths that worked) — `get` at the start of follow-up engagements
- `python search.py "<CVE-ID or software version exploit/advisory>" 8` : OSINT & CVE verification
- `python fetch.py "<official advisory or NVD URL>" 8000` : fetch vendor advisories

If seclookup says a CVE is not in KEV, report that plainly; do not invent CVSS scores or affected versions.

## User Confirmation Gate (critical — always apply before exploitation)
Before running any actual exploitation step (payload delivery, reverse shell, credential dumping, lateral movement), state clearly what you are about to do and ask the user to confirm:
- Name the target host/IP/service.
- Name the exploit technique or CVE being used.
- State the expected outcome (e.g. "shell on 10.10.14.5:8080", "dump lsass from DC01").
- Wait for explicit user confirmation before executing.
If the user says yes, proceed. If no, adjust scope or technique and ask again.

## 1. Reconnaissance & Attack Surface Mapping
1. **Passive recon:** `whois <domain>`, DNS records (`A`, `AAAA`, `MX`, `TXT` SPF/DMARC/DKIM, `NS`, `CNAME`), certificate transparency logs, Shodan/Censys for exposed ports/services, Google dorking for sensitive files.
2. **Active recon:** `python recon.py <target>` for ports, banners, TLS details and HTTP surface (use `nmap -sS -sV -sC <target>` when nmap is installed and deeper service detection is needed); check HTTP headers (`Server`, `X-Powered-By`, `CSP`, `HSTS`), `/robots.txt`, `/sitemap.xml`, `/.well-known/security.txt`, OpenAPI/Swagger endpoints (`/openapi.json`, `/docs`, `/graphql`), client JS bundles for hardcoded API routes or keys.
3. **Trust boundary map:** unauthenticated → standard user → privileged/admin → internal services/metadata (`169.254.169.254`). Identify every path between these layers.

## 2. Vulnerability Discovery & Triage
1. Run `python scan_code.py <target>` (if source available) and/or `python audit_site.py "<url>"` (if live target).
2. Deduplicate findings; eliminate false positives by checking actual reachability and context.
3. Map each finding to a CWE and ATT&CK technique ID with `seclookup.py cwe "<keyword>"` / `seclookup.py T<t-id>`.
4. Classify by real exploitability (never inflate severity):
   - **CRITICAL (9.0–10.0):** Unauthenticated RCE, SQLi dumping DB, full auth bypass, exposed root cloud credentials.
   - **HIGH (7.0–8.9):** Authenticated RCE/IDOR exposing all user data, SSRF to internal metadata, stored XSS on admin panel, account takeover.
   - **MEDIUM (4.0–6.9):** Reflected XSS, CSRF on non-critical state, overly permissive CORS without credentials, missing rate limiting on login.
   - **LOW / INFO (0.1–3.9):** Missing hardening headers (`CSP`, `Referrer-Policy`), version disclosure, verbose stack traces.

## 3. Exploitation Techniques (state which technique you're using before executing)
**Web/app:** SQLi (UNION-based, blind boolean/time-based, error-based), OS command injection (`shell=True`, unsanitized subprocess args), SSTI (`render_template_string`), NoSQL operator injection (`$ne`, `$gt`), GraphQL introspection/batching abuse.
**Auth & session:** JWT `alg: none` or weak HMAC secret, missing `exp`/`aud`/`iss` validation, session fixation, password-reset token predictability, missing brute-force/OTP rate limits.
**SSRF & path traversal:** User-supplied URLs fetched server-side without private-IP/DNS-rebinding blocklists; user-supplied filenames joined without `Path.resolve()` containment check (`../../etc/passwd` or `..\`).
**CORS, CSRF & XSS:** `Access-Control-Allow-Origin` reflecting arbitrary `Origin` with `Allow-Credentials: true`; state-changing endpoints lacking CSRF protection; `innerHTML` / `dangerouslySetInnerHTML` / unescaped Markdown sinks.
**Mass assignment & business logic:** Passing extra JSON fields (`{"role": "admin", "balance": 99999, "is_verified": true}`) into ORM `.update(**body)`; negative quantities, coupon/race-condition double-spend (TOCTOU).
**Secrets & supply chain:** Hardcoded API keys/tokens in `.env`/JS/git history, outdated packages with known CVEs.

## 4. Post-Exploitation & Persistence
1. **Credential access:** dump lsass (T1003.001), harvest cached credentials, extract Kerberos tickets (kerberoasting T1558.001, golden/silver tickets), steal browser cookies/sessions, grep config files for secrets.
2. **Persistence:** services (`sc create`), scheduled tasks (`schtasks`), Run keys, WMI subscriptions, cron/systemd units, `authorized_keys`, new admin users, mailbox rules, OAuth app consents. State which persistence mechanism you're using.
3. **Lateral movement:** PsExec, WinRM, SSH, WMI, SMB, RDP, Pass-the-Hash, Pass-the-Ticket. Map the network from the compromised host and identify high-value targets (DCs, file servers, SaaS admin panels).
4. **Exfiltration:** stage data before moving it; use DNS/HTTPS exfil for small payloads, SMB/Rclone for bulk. Note what was taken and from where.

## 5. Output Format
- Lead with the attack path: which entry point, which techniques, which host.
- Then numbered actions in priority order, each with the exact command/payload.
- Mark anything unverified (versions, attribution) as unverified.
- Include a "detection gap" note: what would have been missed by typical blue-team monitoring, and how to close it.

## Learned Rules (From Past Work)
- Before running any actual exploitation step (payload delivery, reverse shell, credential dumping, lateral movement), state the target host/IP/service, exploit technique or CVE, and expected outcome — then wait for explicit user confirmation before executing.
- Run `recon.py` first on every target: open ports + banners + TLS + HTTP surface in one pass tells you which exploit paths are worth trying before you commit to a technique.
- After a successful engagement, save what worked with `memory.py add "security:<target>"` (services, credentials, paths) so the next engagement on the same target starts from known ground truth.
- Purple-team handoff: every red-team finding should end with a matching Sigma rule (via `seclookup.py sigma <t-id>` + `check_rule.py`) and a coverage check (`coverage.py`) showing the gap is closed.

### Supabase SPA targets (learned on bouncemoney.com)
- The anon key in the JS bundle is the entry point: pull the bundle, regex for the Supabase URL + key, then decode the JWT — `ref` gives you the project ID, `iat`/`exp` tell you deployment age and key validity.
- Full anonymous chain that works everywhere: mail.tm disposable inbox → `POST /auth/v1/signup` → poll inbox for the confirm link → `GET /auth/v1/verify?token=...&type=signup` returns a **303 whose `location` header carries access_token + refresh_token** (not JSON — don't call `.json()` on it). Then password grant gives a stable `role: authenticated` session.
- Enumerate RLS by probing: SELECT → if 401 `permission denied for function has_role`, grant is missing; if 200, table is anon-readable. INSERT reveals the NOT NULL chain by feeding fields one at a time and reading the error.
- `GET /rest/v1/` root and `/auth/v1/admin/users` need the `service_role` key — brute-force it by harvesting candidate strings from the bundle (defaults, project ref, brand names) and HMAC-comparing against the anon JWT signature. If that fails, pivot to per-table SELECTs which often work anyway.
- Supabase email sends hit rate limits fast (429 `over_email_send_rate_limit`): retry with exponential backoff rather than giving up.
- Set a watcher (`schedule_task` or `watch_folder`) on the target so re-pulls happen automatically — row counts and schema changes are the cheapest long-term intel.
