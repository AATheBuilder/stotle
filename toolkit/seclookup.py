"""Offline security reference lookup (no network).

    python seclookup.py CVE-2024-3400          # CISA KEV: is it exploited in the wild? vendor, action, due date
    python seclookup.py kev fortinet            # search KEV by vendor/product/name keyword
    python seclookup.py T1059.001               # ATT&CK technique: tactics, platforms, description, mitigations, detection
    python seclookup.py attack "pass the hash"  # search ATT&CK techniques by keyword
    python seclookup.py CWE-89                  # CWE weakness: name, description, mitigations
    python seclookup.py cwe "path traversal"    # search CWE by keyword
    python seclookup.py sigma lsass             # find example Sigma rules by keyword or technique id (e.g. t1003)

Data lives in sectools/data (CISA KEV, MITRE ATT&CK Enterprise STIX, CWE XML, SigmaHQ rules).
"""
import json, os, pathlib, re, sys, textwrap, xml.etree.ElementTree as ET

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

D = pathlib.Path(os.environ.get("SECTOOLS_HOME") or pathlib.Path(__file__).resolve().parent / "sectools") / "data"
WIN = os.name == "nt"
CMD = "python seclookup.py" if WIN else "seclookup"
CACHE = D / "_index"
W = 110


def wrap(s, n=600, indent="  ", sub=None):
    s = re.sub(r"\(Citation:[^)]*\)", "", " ".join(str(s or "").split()))
    s = re.sub(r"\[([^\]]+)\]\(https?://[^)]+\)", r"\1", s)
    if len(s) > n:
        s = s[:n].rsplit(" ", 1)[0] + " ..."
    return textwrap.fill(s, W, initial_indent=indent, subsequent_indent=sub or " " * len(indent))


def cached(name, src, build):
    c = CACHE / f"{name}.json"
    if c.exists() and c.stat().st_mtime >= src.stat().st_mtime:
        return json.loads(c.read_text(encoding="utf-8"))
    data = build()
    try:  # cache is an optimisation only; read-only installs still work
        CACHE.mkdir(exist_ok=True)
        c.write_text(json.dumps(data), encoding="utf-8")
    except OSError:
        pass
    return data


# ---------------- KEV
def kev():
    return json.loads((D / "cisa_kev.json").read_text(encoding="utf-8"))


def show_kev(v):
    print(f"{v['cveID']}  IN CISA KEV (actively exploited)  added {v['dateAdded']}, federal due date {v.get('dueDate')}")
    print(f"  {v['vendorProject']} {v['product']}: {v['vulnerabilityName']}")
    print(f"  ransomware use: {v.get('knownRansomwareCampaignUse', 'Unknown')}   CWE: {', '.join(v.get('cwes') or []) or '-'}")
    print(wrap(v.get("shortDescription"), 500))
    print(wrap("Action: " + (v.get("requiredAction") or ""), 400))
    print("  NOT stored offline: CVSS, affected/fixed versions, signature IDs, workarounds. Get them from the vendor")
    print(f"  advisory ({'python search.py' if WIN else 'web search for'} \"{v['cveID']} {v['vendorProject']} advisory fixed version\") or say they are unverified.")


def cve(cid):
    data = kev()
    hit = [v for v in data["vulnerabilities"] if v["cveID"].upper() == cid.upper()]
    if hit:
        show_kev(hit[0])
    else:
        print(f"{cid.upper()}: NOT in CISA KEV (catalog {data['catalogVersion']}, {data['count']} entries).")
        print("  That means no confirmed in-the-wild exploitation is listed; it does not mean the CVE is harmless.")
        print("  No CVSS/description is stored offline for non-KEV CVEs; say so rather than guessing details.")


def kev_search(q):
    data = kev(); ql = q.lower()
    hits = [v for v in data["vulnerabilities"] if ql in " ".join([v["vendorProject"], v["product"], v["vulnerabilityName"], v.get("shortDescription", "")]).lower()]
    hits.sort(key=lambda v: v["dateAdded"], reverse=True)
    print(f"KEV matches for '{q}': {len(hits)} (newest first)")
    for v in hits[:25]:
        print(f"  {v['cveID']:<18} {v['dateAdded']}  {v['vendorProject']} {v['product']}: {v['vulnerabilityName'][:70]}")
    if len(hits) > 25:
        print(f"  ... {len(hits) - 25} more")


# ---------------- ATT&CK
def build_attack():
    raw = json.loads((D / "enterprise-attack.json").read_text(encoding="utf-8"))["objects"]
    live = [o for o in raw if not o.get("revoked") and not o.get("x_mitre_deprecated")]
    by_id = {o["id"]: o for o in live}
    ext = lambda o: next((r.get("external_id") for r in o.get("external_references", []) if r.get("source_name") == "mitre-attack"), None)
    tech = {}
    for o in live:
        if o["type"] == "attack-pattern" and ext(o):
            tech[o["id"]] = {"id": ext(o), "name": o["name"], "desc": o.get("description", ""),
                             "tactics": [p["phase_name"] for p in o.get("kill_chain_phases", [])],
                             "platforms": o.get("x_mitre_platforms", []), "detection": o.get("x_mitre_detection", ""),
                             "mitigations": [], "detections": [], "groups": []}
    for r in live:
        if r["type"] != "relationship" or r.get("target_ref") not in tech:
            continue
        src = by_id.get(r["source_ref"]); t = tech[r["target_ref"]]
        if not src:
            continue
        rt = r.get("relationship_type")
        if rt == "mitigates" and src["type"] == "course-of-action":
            t["mitigations"].append(f"{ext(src)} {src['name']}: {' '.join(r.get('description', '').split())[:200]}")
        elif rt == "detects":
            t["detections"].append(f"{ext(src) or ''} {src['name']}".strip())
        elif rt == "uses" and src["type"] == "intrusion-set":
            t["groups"].append(src["name"])
    return {v["id"]: v for v in tech.values()}


def attack():
    return cached("attack", D / "enterprise-attack.json", build_attack)


def technique(tid):
    t = attack().get(tid.upper())
    if not t:
        print(f"{tid}: no such ATT&CK Enterprise technique (or revoked/deprecated)."); return
    print(f"{t['id']} {t['name']}   tactics: {', '.join(t['tactics'])}   platforms: {', '.join(t['platforms'])}")
    print(wrap(t["desc"], 700))
    if t["mitigations"]:
        print("Mitigations:")
        for m in t["mitigations"][:8]:
            print(wrap(m, 230, "  - "))
    if t["detections"]:
        print("Detection strategies: " + "; ".join(t["detections"][:6]))
    elif t["detection"]:
        print("Detection:"); print(wrap(t["detection"], 500))
    subs = sorted(k for k in attack() if k.startswith(t["id"] + "."))
    if subs:
        print("Sub-techniques: " + ", ".join(subs))
    if t["groups"]:
        print(f"Used by {len(t['groups'])} groups, e.g. " + ", ".join(sorted(t["groups"])[:6]))
    print(f"Sigma examples: {CMD} sigma {t['id'].lower()}")


def attack_search(q):
    ql = q.lower(); a = attack()
    scored = []
    for t in a.values():
        s = (3 if ql in t["name"].lower() else 0) + (1 if ql in t["desc"].lower() else 0)
        if s:
            scored.append((s, t))
    scored.sort(key=lambda x: (-x[0], x[1]["id"]))
    print(f"ATT&CK matches for '{q}': {len(scored)}")
    for s, t in scored[:20]:
        print(f"  {t['id']:<10} {t['name']}  [{', '.join(t['tactics'])}]")


# ---------------- CWE
def build_cwe():
    root = ET.parse(D / "cwe.xml").getroot()
    uri = root.tag[1:].split("}")[0]  # schema namespace changes between CWE releases (cwe-7, cwe-8, ...)
    ns = {"c": uri}
    out = {}
    for w in root.iter(f"{{{uri}}}Weakness"):
        if w.get("Status") == "Deprecated":
            continue
        txt = lambda path: " ".join("".join(e.itertext()).split()) if (e := w.find(path, ns)) is not None else ""
        mits = []
        for m in w.findall("c:Potential_Mitigations/c:Mitigation", ns)[:5]:
            ph = m.find("c:Phase", ns); d = m.find("c:Description", ns)
            if d is not None:
                mits.append(f"[{ph.text if ph is not None else '-'}] " + " ".join("".join(d.itertext()).split())[:260])
        out["CWE-" + w.get("ID")] = {"name": w.get("Name"), "desc": txt("c:Description"), "ext": txt("c:Extended_Description")[:500],
                                     "mitigations": mits}
    return out


def cwe():
    return cached("cwe", D / "cwe.xml", build_cwe)


def cwe_show(cid):
    cid = "CWE-" + re.sub(r"\D", "", cid)
    c = cwe().get(cid)
    if not c:
        print(f"{cid}: not found (may be a category/view or deprecated)."); return
    print(f"{cid} {c['name']}")
    print(wrap(c["desc"] + " " + c["ext"], 600))
    if c["mitigations"]:
        print("Mitigations:")
        for m in c["mitigations"]:
            print(wrap(m, 260, "  - "))


def cwe_search(q):
    ql = q.lower(); hits = []
    for k, c in cwe().items():
        s = (3 if ql in c["name"].lower() else 0) + (1 if ql in c["desc"].lower() else 0)
        if s:
            hits.append((s, k, c["name"]))
    hits.sort(key=lambda x: (-x[0], int(x[1][4:])))
    print(f"CWE matches for '{q}': {len(hits)}")
    for s, k, n in hits[:20]:
        print(f"  {k:<9} {n}")


# ---------------- Sigma
def sigma(q):
    ql = q.lower().replace("attack.", ""); base = D / "sigma-rules"
    hits = []
    for p in base.rglob("*.yml"):
        t = p.read_text(encoding="utf-8", errors="replace"); tl = t.lower()
        if ql in tl:
            title = re.search(r"^title:\s*(.+)$", t, re.M)
            lvl = re.search(r"^level:\s*(\w+)", t, re.M)
            ntags = len(re.findall(r"attack\.t\d{4}", tl)) or 1
            score = (2 if ql in (title.group(1).lower() if title else "") else 0) + (2 if f"attack.{ql}" in tl else 0)                 + (1 if str(p.relative_to(base)).startswith("rules" + os.sep) else 0) + (1 if ntags <= 2 else 0)
            hits.append((score, p.relative_to(base), title.group(1).strip() if title else p.stem, lvl.group(1) if lvl else "-"))
    hits.sort(key=lambda h: (-h[0], str(h[1])))
    print(f"Sigma rules matching '{q}': {len(hits)} (best first; open the best one and adapt it)")
    for s, p, t, l in hits[:20]:
        print(f"  [{l}] {t}\n      " + (f"sectools/data/sigma-rules/{p.as_posix()}" if WIN else str(base / p)))


def main():
    a = sys.argv[1:]
    if not a:
        print(__doc__); return
    head, rest = a[0], " ".join(a[1:]).strip()
    h = head.lower()
    if re.fullmatch(r"cve-\d{4}-\d{4,}", h):
        cve(head)
    elif re.fullmatch(r"t\d{4}(\.\d{3})?", h):
        technique(head)
    elif re.fullmatch(r"cwe-?\d+", h):
        cwe_show(head)
    elif h == "kev" and rest:
        kev_search(rest)
    elif h == "attack" and rest:
        technique(rest) if re.fullmatch(r"[tT]\d{4}(\.\d{3})?", rest) else attack_search(rest)
    elif h == "cwe" and rest:
        cwe_show(rest) if re.fullmatch(r"(?i)(cwe-?)?\d+", rest) else cwe_search(rest)
    elif h == "sigma" and rest:
        sigma(rest)
    else:
        print(__doc__)


if __name__ == "__main__":
    main()
