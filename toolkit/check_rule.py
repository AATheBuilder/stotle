"""Validate a detection rule before handing it over.

    python check_rule.py rule.yml                      # Sigma: parse/validate + convert to Splunk & Elastic (Lucene) queries
    python check_rule.py rule.yml --target esql        # pick backends: splunk | lucene | esql (repeatable)
    python check_rule.py rule.yar                      # YARA: compile check
    python check_rule.py rule.yar --sample file.bin    # YARA: compile + run against a sample (file or folder)

Exit code 0 = valid. If it says INVALID, fix the listed errors and run it again.
"""
import argparse, os, pathlib, re, shutil, subprocess, sys, tempfile

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

BIN = pathlib.Path(os.environ.get("SECTOOLS_HOME") or pathlib.Path(__file__).resolve().parent / "sectools") / "bin"
TARGETS = ["splunk", "lucene", "esql"]
WIN = os.name == "nt"


def exe(name):
    """Tool path: bundled .exe on Windows, PATH or sectools/bin on Linux."""
    if WIN:
        return str(BIN / f"{name}.exe")
    return shutil.which(name) or str(BIN / name)



def run(cmd):
    p = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    return p.returncode, (p.stdout + p.stderr).strip()


def backend(name):
    if name == "splunk":
        from sigma.backends.splunk import SplunkBackend
        return SplunkBackend()
    from sigma.backends.elasticsearch import LuceneBackend, ESQLBackend
    return LuceneBackend() if name == "lucene" else ESQLBackend()


def sigma(path, targets):
    from sigma.collection import SigmaCollection
    ok = True
    try:
        coll = SigmaCollection.from_yaml(path.read_text(encoding="utf-8"), collect_errors=True)
    except Exception as e:
        print(f"PARSE ERROR: {e}")
        return False
    for r in coll.rules:
        for e in r.errors:
            print(f"ERROR: {type(e).__name__}: {e}")
            ok = False
    # lint issues from sigma-cli validators: reported, but they don't make the rule invalid
    rc, out = run(["sigma", "check", str(path)])
    issues = re.findall(r"\|\s*\d+\s*\|\s*(\w+Issue)\s*\|\s*(\w+)\s*\|\s*([^|]+?)\s*\|", out)
    issues = [i for i in issues if i[0] != "FilenameLengthIssue"]
    for name, sev, desc in issues:
        print(f"lint ({sev}): {name} - {desc}")
    if not ok:
        return False
    for t in targets:
        try:
            be = backend(t)
        except ImportError:
            print(f"{t}: backend not installed - skipped")
            continue
        try:
            queries = be.convert(coll)
            print(f"{t} query:")
            for q in queries:
                print("  " + str(q))
        except Exception as e:
            print(f"{t} conversion FAILED: {type(e).__name__}: {e}")
            ok = False
    if ok and not issues:
        print("sigma: no errors, no lint issues")
    return ok


def yara_py(path, sample):
    """Same checks via the yara-python library (used where the yara CLI isn't installed)."""
    import yara as Y
    try:
        rules = Y.compile(filepath=str(path), error_on_warning=False)
    except Y.SyntaxError as e:
        print(f"YARA compile FAILED:\n  {e}")
        return False
    print("YARA compile: ok")
    if sample:
        sp = pathlib.Path(sample)
        files = [f for f in sp.rglob("*") if f.is_file()] if sp.is_dir() else [sp]
        lines = []
        for f in files:
            try:
                for m in rules.match(str(f)):
                    lines.append(f"{m.rule} {f}")
                    for s in m.strings[:5]:
                        for inst in s.instances[:2]:
                            lines.append(f"0x{inst.offset:x}:{s.identifier}: {bytes(inst.matched_data)[:60].decode('latin-1')}")
            except Y.Error as e:
                lines.append(f"(skipped {f}: {e})")
        print(f"Matches against {sample}:\n  " + ("\n  ".join(lines) if lines else "(none)"))
    return True


def yara(path, sample):
    if not WIN and not shutil.which("yarac"):
        return yara_py(path, sample)
    with tempfile.TemporaryDirectory() as td:
        rc, out = run([exe("yarac64" if WIN else "yarac"), str(path), str(pathlib.Path(td) / "r.bin")])
    if rc != 0:
        print("YARA compile FAILED:\n  " + out.replace("\n", "\n  "))
        return False
    print("YARA compile: ok" + (f"\n  warnings: {out}" if out else ""))
    if sample:
        cmd = [exe("yara64" if WIN else "yara"), "-s", "-w"] + (["-r"] if pathlib.Path(sample).is_dir() else []) + [str(path), str(sample)]
        rc, out = run(cmd)
        print(f"Matches against {sample}:\n  " + (out.replace("\n", "\n  ") if out else "(none)"))
    return True


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("rule")
    ap.add_argument("--target", choices=TARGETS, action="append")
    ap.add_argument("--sample")
    a = ap.parse_args()
    p = pathlib.Path(a.rule)
    if not p.exists():
        sys.exit(f"Error: not found: {a.rule}")
    if p.suffix.lower() in (".yml", ".yaml"):
        ok = sigma(p, a.target or ["splunk", "lucene"])
    elif p.suffix.lower() in (".yar", ".yara"):
        ok = yara(p, a.sample)
    else:
        sys.exit("Unknown rule type: use .yml/.yaml (Sigma) or .yar/.yara (YARA)")
    print("RESULT:", "VALID" if ok else "INVALID - fix the errors above and re-run")
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
