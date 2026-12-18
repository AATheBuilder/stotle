"""Offline multi-scanner for code and config: semgrep + bandit + gitleaks + trivy (+ osv-scanner opt-in).

    python scan_code.py <file_or_folder> [--max 40] [--deps-online] [--json out.json]

Prints one compact, severity-ranked list. Everything runs locally:
  semgrep  - offline rules in sectools/data/semgrep-rules, metrics off
  bandit   - Python security linter
  gitleaks - hard-coded secrets (values redacted)
  trivy    - vulnerable dependencies + IaC/Docker/K8s misconfig (local DB)
  osv-scanner only with --deps-online (sends package names/versions to api.osv.dev)
"""
import argparse, json, os, pathlib, re, shutil, subprocess, sys, tempfile, time

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

HERE = pathlib.Path(__file__).resolve().parent
ST = pathlib.Path(os.environ.get("SECTOOLS_HOME") or HERE / "sectools")
BIN = ST / "bin"
RULES = ST / "data" / "semgrep-rules"
WIN = os.name == "nt"


def exe(name):
    """Tool path: bundled .exe on Windows, PATH or sectools/bin on Linux."""
    if WIN:
        return str(BIN / f"{name}.exe")
    return shutil.which(name) or str(BIN / name)

SEV_RANK = {"CRITICAL": 0, "HIGH": 1, "ERROR": 1, "MEDIUM": 2, "WARNING": 2, "LOW": 3, "INFO": 4, "UNKNOWN": 4}
SKIP_DIRS = {"node_modules", ".git", "venv", ".venv", "__pycache__", "dist", "build", "sectools"}

EXT_RULES = {
    ".py": ["python"], ".js": ["javascript"], ".jsx": ["javascript"], ".mjs": ["javascript"], ".cjs": ["javascript"],
    ".ts": ["typescript", "javascript"], ".tsx": ["typescript", "javascript"], ".java": ["java"], ".go": ["go"],
    ".php": ["php"], ".rb": ["ruby"], ".cs": ["csharp"], ".c": ["c"], ".h": ["c"], ".rs": ["rust"],
    ".kt": ["kotlin"], ".swift": ["swift"], ".scala": ["scala"], ".sh": ["bash"], ".bash": ["bash"],
    ".html": ["html"], ".htm": ["html"], ".tf": ["terraform"], ".yaml": ["yaml"], ".yml": ["yaml"],
    ".json": ["json"], ".sol": ["solidity"], ".ex": ["elixir"], ".exs": ["elixir"],
}


def run(cmd, timeout=600, cwd=None):
    env = dict(os.environ, SEMGREP_SEND_METRICS="off", SEMGREP_ENABLE_VERSION_CHECK="0", PYTHONIOENCODING="utf-8")
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace",
                           timeout=timeout, cwd=cwd, env=env)
        return p.returncode, p.stdout, p.stderr
    except FileNotFoundError:
        return 127, "", f"not found: {cmd[0]}"
    except subprocess.TimeoutExpired:
        return 124, "", "timeout"


def collect_exts(target):
    if target.is_file():
        return {target.suffix.lower()} | ({"dockerfile"} if target.name.lower().startswith("dockerfile") else set())
    exts = set()
    for root, dirs, files in os.walk(target):
        dirs[:] = [d for d in dirs if d not in SKIP_DIRS]
        for f in files:
            exts.add(pathlib.Path(f).suffix.lower())
            if f.lower().startswith("dockerfile"):
                exts.add("dockerfile")
    return exts


def finding(tool, sev, rule, path, line, msg, extra=""):
    return {"tool": tool, "sev": (sev or "UNKNOWN").upper(), "rule": rule, "path": str(path), "line": line,
            "msg": " ".join(str(msg).split())[:220], "extra": extra}


def do_semgrep(target, exts, out, notes):
    dirs = sorted({d for e in exts for d in EXT_RULES.get(e, [])} | ({"dockerfile"} if "dockerfile" in exts else set()))
    dirs = [d for d in dirs if (RULES / d).is_dir()]
    if not dirs:
        notes.append("semgrep: no rule set for these file types"); return
    cmd = ["semgrep", "scan", "--metrics=off", "--disable-version-check", "--json", "--quiet", "--timeout", "30"]
    for d in dirs:
        cmd += ["--config", str(RULES / d)]
    cmd.append(str(target))
    t = time.time(); rc, so, se = run(cmd, timeout=900)
    try:
        data = json.loads(so)
    except json.JSONDecodeError:
        notes.append(f"semgrep failed (rc={rc}): {se.strip()[:200]}"); return
    for r in data.get("results", []):
        md = r.get("extra", {}).get("metadata", {}) or {}
        cwe = md.get("cwe")
        cwe = (cwe[0] if isinstance(cwe, list) and cwe else cwe) or ""
        out.append(finding("semgrep", r["extra"].get("severity"), r["check_id"].split(".")[-1], r["path"],
                           r["start"]["line"], r["extra"].get("message", ""), str(cwe)[:60]))
    notes.append(f"semgrep: rules [{', '.join(dirs)}], {len(data.get('results', []))} findings, {round(time.time()-t)}s")


def do_bandit(target, exts, out, notes):
    if ".py" not in exts:
        return
    cmd = [sys.executable, "-m", "bandit"] + (["-r"] if target.is_dir() else []) + [str(target), "-f", "json", "-q"]
    if target.is_dir():
        cmd += ["-x", ",".join(str(target / d) for d in SKIP_DIRS)]
    rc, so, se = run(cmd)
    try:
        data = json.loads(so)
    except json.JSONDecodeError:
        notes.append(f"bandit failed: {se.strip()[:200]}"); return
    for r in data.get("results", []):
        cwe = r.get("issue_cwe", {}) or {}
        out.append(finding("bandit", r.get("issue_severity"), f"{r.get('test_id')} {r.get('test_name')}", r.get("filename"),
                           r.get("line_number"), r.get("issue_text"), f"CWE-{cwe.get('id')}" if cwe.get("id") else ""))
    notes.append(f"bandit: {len(data.get('results', []))} findings")


def do_gitleaks(target, out, notes):
    with tempfile.TemporaryDirectory() as td:
        rep = pathlib.Path(td) / "gl.json"
        rc, so, se = run([exe("gitleaks"), "dir", str(target), "--redact", "--no-banner", "-f", "json", "-r", str(rep), "--exit-code", "0"])
        if not rep.exists():
            notes.append(f"gitleaks failed: {se.strip()[:200]}"); return
        data = json.loads(rep.read_text(encoding="utf-8") or "[]")
    for r in data:
        out.append(finding("gitleaks", "HIGH", r.get("RuleID"), r.get("File"), r.get("StartLine"),
                           f"Hard-coded secret ({r.get('Description')}); value redacted", "CWE-798"))
    notes.append(f"gitleaks: {len(data)} secrets")


def do_trivy(target, out, notes):
    cache = ST / "data" / "trivy-cache"
    # offline: never update the DB or checks; scan cache in memory; run from temp so no stray trivy.yaml is read
    rc, so, se = run([exe("trivy"), "fs", "--scanners", "vuln,misconfig", "--format", "json", "--quiet",
                      "--cache-dir", str(cache), "--cache-backend", "memory", "--skip-db-update",
                      "--skip-check-update", str(target)], timeout=900, cwd=tempfile.gettempdir())
    try:
        data = json.loads(so)
    except json.JSONDecodeError:
        notes.append(f"trivy failed: {se.strip()[:200]}"); return
    n = 0
    for res in data.get("Results", []) or []:
        for v in res.get("Vulnerabilities", []) or []:
            n += 1
            fix = v.get("FixedVersion") or "no fix yet"
            out.append(finding("trivy", v.get("Severity"), v.get("VulnerabilityID"), res.get("Target"), "",
                               f"{v.get('PkgName')} {v.get('InstalledVersion')} -> fixed in {fix}: {v.get('Title') or ''}",
                               ",".join(v.get("CweIDs") or [])[:60]))
        for m in res.get("Misconfigurations", []) or []:
            if m.get("Status") == "PASS":
                continue
            n += 1
            line = (m.get("CauseMetadata") or {}).get("StartLine") or ""
            out.append(finding("trivy", m.get("Severity"), m.get("ID") or m.get("AVDID"), res.get("Target"), line,
                               f"{m.get('Title')}: {m.get('Resolution') or ''}"))
    notes.append(f"trivy: {n} vuln/misconfig findings")


def do_osv(target, out, notes):
    rc, so, se = run([exe("osv-scanner"), "scan", "source", "-r", str(target), "--format", "json"], timeout=600)
    try:
        data = json.loads(so)
    except json.JSONDecodeError:
        notes.append(f"osv-scanner: {se.strip()[:160] or 'no lockfiles found'}"); return
    n = 0
    for res in data.get("results", []) or []:
        for pkg in res.get("packages", []) or []:
            for v in pkg.get("vulnerabilities", []) or []:
                n += 1
                p = pkg.get("package", {})
                out.append(finding("osv", "HIGH", v.get("id"), res.get("source", {}).get("path"), "",
                                   f"{p.get('name')} {p.get('version')}: {v.get('summary') or ''}"))
    notes.append(f"osv-scanner (online): {n} vulnerable packages")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("target")
    ap.add_argument("--max", type=int, default=40)
    ap.add_argument("--deps-online", action="store_true")
    ap.add_argument("--json", default="")
    a = ap.parse_args()
    target = pathlib.Path(a.target)
    if not target.is_absolute():
        target = (pathlib.Path.cwd() / target)
    if not target.exists():
        sys.exit(f"Error: not found: {a.target}")
    exts = collect_exts(target)
    out, notes = [], []
    do_semgrep(target, exts, out, notes)
    do_bandit(target, exts, out, notes)
    do_gitleaks(target, out, notes)
    do_trivy(target, out, notes)
    if a.deps_online:
        do_osv(target, out, notes)

    # merge the same weakness (same file, line and CWE) reported by several tools/rules
    import re as _re
    seen, uniq = {}, []
    for f in sorted(out, key=lambda f: (SEV_RANK.get(f["sev"], 4), f["path"], str(f["line"]))):
        cwe = _re.search(r"CWE-(\d+)", f["extra"])
        key = (f["path"], f["line"], cwe.group(1) if cwe and f["line"] else f["rule"])
        if key in seen:
            seen[key]["also"].append(f"{f['tool']}:{f['rule']}")
            continue
        f["also"] = []
        seen[key] = f; uniq.append(f)

    base = target if target.is_dir() else target.parent
    print(f"SCAN {target}  ->  {len(uniq)} findings ({len(out)} raw)")
    for n in notes:
        print("  " + n)
    counts = {}
    for f in uniq:
        counts[f["sev"]] = counts.get(f["sev"], 0) + 1
    print("  by severity: " + ", ".join(f"{k}={v}" for k, v in sorted(counts.items(), key=lambda kv: SEV_RANK.get(kv[0], 4))))
    print()
    for f in uniq[: a.max]:
        try:
            rel = pathlib.Path(f["path"]).resolve().relative_to(base.resolve())
        except Exception:
            rel = f["path"]
        loc = f"{rel}:{f['line']}" if f["line"] else str(rel)
        cwe = re.search(r"CWE-\d+", f["extra"] or "")
        extra = f" [{cwe.group(0) if cwe else f['extra']}]" if f["extra"] else ""
        also = f" (+{', '.join(f['also'])})" if f["also"] else ""
        print(f"[{f['sev']}] {f['tool']}:{f['rule']}{also}  {loc}{extra}\n    {f['msg'][:170]}")
    if len(uniq) > a.max:
        print(f"\n... {len(uniq) - a.max} more (raise --max or use --json)")
    if a.json:
        pathlib.Path(a.json).write_text(json.dumps(uniq, indent=1), encoding="utf-8")
        print(f"\nfull results -> {a.json}")
    print("\nVerify each finding in the code before reporting it; scanners produce false positives.")


if __name__ == "__main__":
    main()
