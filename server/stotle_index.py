"""A local search index over folders the user chooses: Stotle's search_my_files tool.

Text, code, PDF, Word, Excel and PowerPoint files are cut into passages and kept in one SQLite file
(data/index.db) with full-text search (FTS5, BM25 ranking). Nothing leaves the PC and no model or
graphics memory is used. Indexing is incremental: only new and changed files are read again.

    idx = Index(Path("data/index.db"))
    idx.sync([r"C:\\Users\\me\\Documents\\Notes"])       # blocking: call it in a thread
    idx.search("lease renewal date", k=8)

    python stotle_index.py <folder> "<query>"            # try it from a terminal
"""
from __future__ import annotations

import os
import re
import sqlite3
import threading
import time
from pathlib import Path

TEXT_EXT = {".txt", ".md", ".markdown", ".rst", ".log", ".csv", ".tsv", ".json", ".yaml", ".yml", ".toml", ".ini", ".cfg",
            ".xml", ".html", ".htm", ".css", ".js", ".jsx", ".ts", ".tsx", ".py", ".ps1", ".bat", ".sh", ".sql", ".c", ".h",
            ".cpp", ".hpp", ".cs", ".java", ".go", ".rs", ".rb", ".php", ".swift", ".kt", ".r", ".tex", ".srt", ".vtt"}
DOC_EXT = {".pdf", ".docx", ".xlsx", ".pptx"}
SKIP_DIRS = {".git", "node_modules", "__pycache__", ".venv", "venv", "dist", "build", ".cache", "site-packages",
             "appdata", "$recycle.bin", "windows", "program files", "program files (x86)"}
MAX_TEXT, MAX_DOC = 2_000_000, 60_000_000      # bytes: larger files are skipped
MAX_FILES = 40_000
CHUNK, OVERLAP = 1400, 200                      # characters per passage
STOP = set("a an and are as at be but by for from has have how i if in is it its my of on or so that the their then there "
           "these this to was we were what when where which who why will with you your do does did can could should would "
           "me our about into over under than not no".split())


def _chunks(text: str, unit: str):
    """(where, passage) pairs. For plain text 'where' is a line range."""
    lines = text.splitlines()
    buf, size, start = [], 0, 1
    for i, line in enumerate(lines, 1):
        line = line.rstrip()
        if len(line) > CHUNK:                      # minified or one-line files: hard cut
            line = line[:CHUNK]
        buf.append(line)
        size += len(line) + 1
        if size >= CHUNK:
            yield f"{unit} {start}-{i}", "\n".join(buf)
            keep, kept = [], 0
            for prev in reversed(buf):             # carry the tail over so a passage never starts mid-thought
                if kept + len(prev) > OVERLAP:
                    break
                keep.insert(0, prev)
                kept += len(prev) + 1
            buf, size, start = keep, kept, i - len(keep) + 1
    if any(x.strip() for x in buf) and (size > OVERLAP or start == 1):
        yield f"{unit} {start}-{len(lines)}", "\n".join(buf)


def _pieces(where: str, text: str):
    text = text.strip()
    if not text:
        return
    if len(text) <= CHUNK + OVERLAP:
        yield where, text
        return
    for i in range(0, len(text), CHUNK - OVERLAP):
        yield where, text[i:i + CHUNK]


def read_passages(path: Path):
    """(where, text) passages of one file; raises when it cannot be read."""
    ext = path.suffix.lower()
    if ext == ".pdf":
        import pymupdf
        with pymupdf.open(str(path)) as doc:
            for n, page in enumerate(doc, 1):
                yield from _pieces(f"page {n}", page.get_text("text") or "")
    elif ext == ".docx":
        import docx
        d = docx.Document(str(path))
        text = "\n".join(p.text for p in d.paragraphs)
        for t in d.tables:
            for row in t.rows:
                text += "\n" + " | ".join(c.text.strip() for c in row.cells)
        yield from _chunks(text, "paragraphs")
    elif ext == ".xlsx":
        import openpyxl
        wb = openpyxl.load_workbook(str(path), read_only=True, data_only=True)
        try:
            for ws in wb.worksheets:
                rows = []
                for r, row in enumerate(ws.iter_rows(values_only=True), 1):
                    cells = [str(c) for c in row if c is not None and str(c).strip()]
                    if cells:
                        rows.append(" | ".join(cells))
                    if r >= 5000:
                        break
                yield from _pieces(f"sheet {ws.title}", "\n".join(rows))
        finally:
            wb.close()
    elif ext == ".pptx":
        import pptx
        for n, slide in enumerate(pptx.Presentation(str(path)).slides, 1):
            parts = [sh.text_frame.text for sh in slide.shapes if getattr(sh, "has_text_frame", False) and sh.has_text_frame]
            yield from _pieces(f"slide {n}", "\n".join(parts))
    else:
        raw = path.read_bytes()
        if b"\x00" in raw[:4000]:
            return                                  # binary
        yield from _chunks(raw.decode("utf-8", errors="replace"), "lines")


def _wanted(path: Path) -> bool:
    ext = path.suffix.lower()
    return ext in TEXT_EXT or ext in DOC_EXT


def _walk(root: Path):
    if root.is_file():
        yield root
        return
    for dp, dns, fns in os.walk(root):
        dns[:] = [d for d in dns if d.lower() not in SKIP_DIRS and not d.startswith((".", "~", "$"))]
        for f in fns:
            if not f.startswith("~$"):
                yield Path(dp) / f


def fts_query(text: str) -> str:
    """Free text -> an FTS5 query: quoted phrases stay phrases, the other words are OR-ed (BM25 rewards more matches)."""
    phrases = re.findall(r'"([^"]{2,80})"', text)
    rest = re.sub(r'"[^"]*"', " ", text)
    words = [w for w in re.findall(r"[\w][\w'-]*", rest.lower()) if len(w) > 1 and w not in STOP]
    if not words and not phrases:
        words = re.findall(r"\w+", text.lower())
    terms = ['"' + p.replace('"', "") + '"' for p in phrases] + ['"' + w.replace('"', "") + '"' for w in dict.fromkeys(words)]
    return " OR ".join(terms[:24])


class Index:
    def __init__(self, db_path: Path):
        self.path = Path(db_path)
        self.lock = threading.Lock()
        self.last_sync = 0.0
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self._db() as db:
            db.execute("CREATE TABLE IF NOT EXISTS files(path TEXT PRIMARY KEY, folder TEXT, mtime REAL, size INTEGER, chunks INTEGER)")
            db.execute("CREATE VIRTUAL TABLE IF NOT EXISTS passages USING fts5(text, path UNINDEXED, loc UNINDEXED, "
                       "tokenize='porter unicode61 remove_diacritics 2')")

    def _db(self) -> sqlite3.Connection:
        db = sqlite3.connect(str(self.path), timeout=30)
        db.execute("PRAGMA journal_mode=WAL")
        return db

    def sync(self, folders: list[str], progress=None, budget: float = 900.0) -> dict:
        """Bring the index in line with the folders. Returns counts; stops politely after 'budget' seconds."""
        t0 = time.time()
        stats = {"files": 0, "added": 0, "removed": 0, "failed": 0, "partial": False}
        with self.lock, self._db() as db:
            roots = [str(Path(f).resolve()) for f in folders if f and Path(f).exists()]
            known = {p: (m, s) for p, m, s in db.execute("SELECT path, mtime, size FROM files")}
            seen = set()
            for root in roots:
                for f in _walk(Path(root)):
                    if len(seen) >= MAX_FILES:
                        stats["partial"] = True
                        break
                    if not _wanted(f):
                        continue
                    try:
                        st = f.stat()
                    except OSError:
                        continue
                    if st.st_size > (MAX_DOC if f.suffix.lower() in DOC_EXT else MAX_TEXT) or st.st_size == 0:
                        continue
                    key = str(f)
                    seen.add(key)
                    if known.get(key) == (st.st_mtime, st.st_size):
                        continue
                    if time.time() - t0 > budget:
                        stats["partial"] = True
                        seen.update(k for k in known if k.startswith(root))     # keep what is not reached yet
                        break
                    try:
                        rows = [(text, key, where) for where, text in read_passages(f)]
                    except Exception:
                        rows = []
                        stats["failed"] += 1
                    db.execute("DELETE FROM passages WHERE path = ?", (key,))
                    db.executemany("INSERT INTO passages(text, path, loc) VALUES (?, ?, ?)", rows)
                    db.execute("INSERT OR REPLACE INTO files VALUES (?, ?, ?, ?, ?)", (key, root, st.st_mtime, st.st_size, len(rows)))
                    stats["added"] += 1
                    if progress and stats["added"] % 20 == 0:
                        progress(stats["added"], f.name)
                    if stats["added"] % 200 == 0:
                        db.commit()
            for key in (set() if stats["partial"] else set(known) - seen):
                db.execute("DELETE FROM passages WHERE path = ?", (key,))
                db.execute("DELETE FROM files WHERE path = ?", (key,))
                stats["removed"] += 1
            stats["files"] = db.execute("SELECT COUNT(*) FROM files").fetchone()[0]
        self.last_sync = time.time()
        stats["secs"] = round(time.time() - t0, 1)
        return stats

    def search(self, query: str, k: int = 8, folder: str | None = None) -> list[dict]:
        q = fts_query(query)
        if not q:
            return []
        sql = ("SELECT path, loc, snippet(passages, 0, '', '', ' … ', 90), bm25(passages) FROM passages "
               "WHERE passages MATCH ? ORDER BY bm25(passages) LIMIT ?")
        with self._db() as db:
            rows = db.execute(sql, (q, max(k * 6, 40))).fetchall()
        out, per_file = [], {}
        want = str(Path(folder).resolve()).lower() if folder else None
        for path, loc, snip, score in rows:
            if want and not path.lower().startswith(want):
                continue
            if per_file.get(path, 0) >= 2:          # at most two passages from one file: variety beats repetition
                continue
            per_file[path] = per_file.get(path, 0) + 1
            out.append({"path": path, "loc": loc, "text": re.sub(r"\s*\n\s*", "\n", snip).strip(), "score": round(-score, 2)})
            if len(out) >= k:
                break
        return out

    def stats(self) -> dict:
        with self._db() as db:
            files, passages = db.execute("SELECT COUNT(*), COALESCE(SUM(chunks), 0) FROM files").fetchone()
            folders = dict(db.execute("SELECT folder, COUNT(*) FROM files GROUP BY folder").fetchall())
        return {"files": files, "passages": passages, "folders": folders}


if __name__ == "__main__":
    import sys
    import tempfile
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    if len(sys.argv) < 3:
        raise SystemExit('usage: python stotle_index.py <folder> "<query>"')
    ix = Index(Path(tempfile.gettempdir()) / "stotle-index-try.db")
    print(ix.sync([sys.argv[1]], progress=lambda n, name: print(f"  {n} files... {name}")))
    for hit in ix.search(sys.argv[2]):
        print(f"\n{hit['path']} ({hit['loc']}) score {hit['score']}\n  " + hit["text"].replace("\n", "\n  "))
