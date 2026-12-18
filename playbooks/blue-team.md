# Blue Team Playbook: Incident Response, Log Triage, Hardening, Detection Engineering

Defensive work on systems the user owns or runs. Everything below runs offline unless noted.

For offensive exploitation, post-exploitation and lateral movement use `red-team.md` instead.

## Tools (run with exec_shell_command, from the working folder)
- `python seclookup.py CVE-2024-3400` : is it in CISA KEV (exploited in the wild)? vendor, required action, ransomware use
- `python seclookup.py kev <vendor or product>` : recent exploited CVEs for a product the user runs
- `python seclookup.py T1003.001` : ATT&CK technique: tactics, platforms, mitigations (M-ids), detection strategy, groups
- `python seclookup.py attack "<behaviour>"` : map an observed behaviour to technique IDs
- `python seclookup.py CWE-89` / `cwe "<keyword>"` : weakness definition + mitigations
- `python seclookup.py sigma <keyword or t1059.001>` : find SigmaHQ example rules; `read_file` the best one as a starting point
- `python check_rule.py <rule.yml>` : validate a Sigma rule and convert it to Splunk + Elastic queries
- `python check_rule.py <rule.yar> --sample <file_or_folder>` : compile a YARA rule and test it
- `python scan_code.py <path>` : semgrep + bandit + gitleaks + trivy (deps, Dockerfile, Terraform, K8s)
- `python read_doc.py <log> --search "<term>"` and `python analyze_data.py <csv>` for log files
- `python timeline.py <log1> <log2> ... [--since ...] [--until ...] [--filter "<regex>"]` : merge many log sources (syslog, JSON-lines, CSV) into one sorted UTC timeline; normalises timezones; unparseable lines are kept separately
- `python coverage.py <folder_with_sigma_rules> [--platform windows]` : ATT&CK detection coverage map — tactics with covered technique IDs and prioritised gaps
- `python memory.py add/get/list "security:<project>"` : persistent baselines per project (stack, log sources present, past incidents) — `get` it at the start of every follow-up

If seclookup says a CVE is not in KEV, report that plainly; do not invent CVSS scores or affected versions. Use `python search.py` / `python fetch.py` for vendor advisories when the user needs version details.

## 1. Incident response (follow this order, say which phase you are in)
1. **Triage (minutes):** what was seen, where, when (UTC), which accounts/hosts. Severity = data/credential exposure x spread x business impact.
2. **Contain:** isolate the host (EDR network containment or pull from VLAN, don't power off: memory is evidence), disable/reset affected accounts, revoke sessions and tokens (OAuth refresh tokens, API keys, cloud access keys), block IOCs at firewall/proxy/DNS.
3. **Preserve evidence before changing anything else:** memory capture (e.g. WinPmem/DumpIt), triage collection (KAPE / Velociraptor), copy logs off-box, note hashes (SHA-256) and times. Keep a timestamped action log.
3b. **Build the timeline first:** run `python timeline.py` over every log source you collected (host logs, EDR exports, cloud trails, web/proxy logs) so all events land in one UTC-sorted view before you start correlating. This is the backbone of the IR conclusion.
4. **Scope:** hunt the same IOCs/TTPs across the estate; check for persistence (services, scheduled tasks, Run keys, WMI subscriptions, cron, systemd units, authorized_keys, new admin users, mailbox rules, OAuth app consents).
5. **Eradicate & recover:** remove persistence, patch the entry point, rotate every credential the attacker could have touched (krbtgt twice for domain compromise), rebuild rather than clean when in doubt, restore from known-good backups, monitor closely afterwards.
6. **Lessons:** root cause, timeline, which detection fired or should have; write the missing detection (section 3).

## 2. Log triage quick reference
**Windows Security:** 4624/4625 logon success/fail (Logon Type 3 network, 10 RDP), 4648 explicit creds, 4672 admin logon, 4688 process creation (enable command-line auditing), 4697/7045 service installed, 4698 scheduled task, 4720/4728/4732 user created / added to group, 4769 Kerberos TGS (RC4 0x17 = possible Kerberoasting), 1102 log cleared.
**Sysmon:** 1 process, 3 network, 7 image load, 8 CreateRemoteThread, 10 process access (lsass = T1003.001), 11 file create, 13 registry set, 22 DNS.
**Linux:** /var/log/auth.log or secure (sshd, sudo), journalctl -u sshd, `last`/`lastb`, auditd execve, new cron/systemd units, ~/.ssh/authorized_keys changes.
**Web/proxy:** spikes in 4xx/5xx from one IP, `../`, `UNION SELECT`, `${jndi:`, `/etc/passwd`, long base64 in params, unusual user agents, POSTs to upload paths followed by GETs to new .php/.jsp/.aspx files (web shell).
**Cloud:** AWS CloudTrail (ConsoleLogin without MFA, CreateAccessKey, AttachUserPolicy, StopLogging, PutBucketPolicy), Azure/Entra sign-in logs (impossible travel, legacy auth, new MFA method, consent grants), M365 (New-InboxRule forwarding).
Map each suspicious item to an ATT&CK ID with `seclookup.py attack "<behaviour>"` and state confidence.

## 3. Detection engineering workflow
1. Name the behaviour and ATT&CK ID; check the log source actually exists in the user's environment.
2. `python seclookup.py sigma <t-id>`: read one strong existing rule and adapt it rather than starting blank.
3. Write the rule to a `.yml` file: unique `id` (UUID), `title`, `status: experimental`, `description`, `logsource`, `detection` with named selections + `condition`, `falsepositives`, `level`, `tags: [attack.<tactic>, attack.t####]`.
4. Run `python check_rule.py <file>`. Fix every ERROR and re-run until RESULT: VALID. Give the user the rule plus the converted Splunk/Elastic query it printed.
5. State expected false positives and a tuning filter (`filter_*` selection + `condition: selection and not filter_*`).
YARA: meaningful strings (avoid very short ones), a `condition` with filesize limits and `uint16(0) == 0x5A4D` for PE files; compile and test with `check_rule.py <rule.yar> --sample <file>`.
6. **Purple-team handoff:** after writing rules, run `python coverage.py <sigma-folder> --platform <os>` to see which tactics/techniques are still uncovered, then write rules for the biggest early-tactic gaps (initial-access, execution, credential-access) before later-stage ones.

## Learned Rules (From Past Work)
- Start every incident by fingerprinting the environment (what logs exist, what platforms are present) and storing it with `memory.py add "security:<project>"`; follow-ups then begin from `memory.py get` instead of re-deriving the stack.
- Build the super-timeline with `timeline.py` before correlating: timezone normalisation across sources is where IR conclusions usually go wrong.
- Close the loop: every IR case ends with a detection rule validated by `check_rule.py` AND a coverage check with `coverage.py` so the same technique is not missed twice.

## 4. Hardening checklists (give concrete commands/config, not just the item)
**Windows:** LSA protection (RunAsPPL=1) + Credential Guard, disable WDigest (UseLogonCredential=0), LAPS for local admin, disable SMBv1 and LLMNR/NBT-NS, SMB signing required, ASR rules (block credential stealing from lsass, Office child processes), PowerShell script-block + module logging, Sysmon with a maintained config, restrict RDP (NLA, no internet exposure).
**Linux:** SSH `PasswordAuthentication no`, `PermitRootLogin no`, key-only + fail2ban/rate limit; unattended security updates; minimal listening services (`ss -tulpn`); auditd rules for execve and sensitive files; correct permissions on /etc/shadow, sudoers; firewall default-deny inbound (nftables/ufw).
**Web/app:** TLS 1.2+ only, HSTS, CSP, secure cookies (HttpOnly, Secure, SameSite), parameterised queries, server-side authz on every object, secrets in a vault/env not code, dependency scanning in CI (`scan_code.py`).
**Containers/IaC:** non-root USER, pinned image digests, no secrets in layers, read-only root FS, drop capabilities; run `scan_code.py` on Dockerfiles/Terraform/K8s manifests and fix HIGH/CRITICAL.
**Cloud:** MFA everywhere (phishing-resistant for admins), no long-lived root/owner keys, least-privilege roles, CloudTrail/activity logs on and immutable, public bucket/storage blocks, alert on logging changes.

## 5. Output format
- Lead with the verdict (e.g. "Likely compromised via exposed RDP; contain host X now").
- Then numbered actions in priority order, each with the exact command/config.
- Detection rules in code blocks, after check_rule.py passed. Mention it was validated.
- Mark anything unverified (versions, attribution) as unverified.
- End detection-engineering work with a coverage map from `coverage.py` showing covered tactics and the top gaps to close next.
