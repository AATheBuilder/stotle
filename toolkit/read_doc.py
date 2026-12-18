#!/usr/bin/env python3
"""
Fast local document reader & search CLI for PDF, Word (.docx), Excel (.xlsx), PowerPoint (.pptx), and text files.
Prevents context overflow on large documents by supporting page/slide ranges and exact keyword search with citations.

Usage:
  python read_doc.py <file> [max_chars=12000]
  python read_doc.py <file> --pages 1-5
  python read_doc.py <file> --search "<keyword>"
"""

import os
import re
import sys
from pathlib import Path


def parse_page_range(spec: str, total: int) -> list[int]:
    pages: set[int] = set()
    for part in spec.split(","):
        part = part.strip()
        if "-" in part:
            a, b = part.split("-", 1)
            lo = max(1, int(a))
            hi = min(total, int(b))
            pages.update(range(lo, hi + 1))
        elif part.isdigit():
            p = int(part)
            if 1 <= p <= total:
                pages.add(p)
    return sorted(pages)


def read_pdf(path: Path, page_spec: str | None, query: str | None, max_chars: int) -> str:
    import pymupdf

    doc = pymupdf.open(str(path))
    total = len(doc)
    meta = doc.metadata or {}
    header = [f"FILE: {path.name} (PDF, {total} pages, title={meta.get('title') or 'N/A'})"]
    indices = parse_page_range(page_spec, total) if page_spec else list(range(1, total + 1))

    if query:
        q_low = query.lower()
        hits = []
        for pno in indices:
            txt = doc[pno - 1].get_text("text") or ""
            for line in txt.splitlines():
                if q_low in line.lower():
                    hits.append(f"[Page {pno}] {line.strip()}")
        header.append(f"SEARCH '{query}': {len(hits)} matching lines")
        return "\n".join(header + hits[:80])[:max_chars]

    out = header
    used = len(out[0])
    for pno in indices:
        txt = (doc[pno - 1].get_text("text") or "").strip()
        chunk = f"\n--- [Page {pno}/{total}] ---\n{txt}"
        if used + len(chunk) > max_chars:
            rem = max_chars - used
            if rem > 120:
                out.append(chunk[:rem] + f"\n... [truncated; use --pages {pno}-{min(total, pno+4)} or --search '<term>']")
            break
        out.append(chunk)
        used += len(chunk)
    return "\n".join(out)


def read_docx(path: Path, query: str | None, max_chars: int) -> str:
    import docx

    d = docx.Document(str(path))
    blocks = [f"FILE: {path.name} (DOCX, {len(d.paragraphs)} paragraphs, {len(d.tables)} tables)"]
    lines = []
    for idx, p in enumerate(d.paragraphs, 1):
        t = p.text.strip()
        if t:
            prefix = f"[H] " if (p.style and "Heading" in (p.style.name or "")) else ""
            lines.append(f"{prefix}{t}")
    for ti, tbl in enumerate(d.tables, 1):
        lines.append(f"\n--- [Table {ti}] ---")
        for row in tbl.rows[:60]:
            vals = [c.text.replace("\n", " ").strip() for c in row.cells]
            lines.append(" | ".join(vals))

    if query:
        q_low = query.lower()
        hits = [ln for ln in lines if q_low in ln.lower()]
        return "\n".join(blocks + [f"SEARCH '{query}': {len(hits)} matches"] + hits[:80])[:max_chars]
    return "\n".join(blocks + lines)[:max_chars]


def read_xlsx(path: Path, query: str | None, max_chars: int) -> str:
    import openpyxl

    wb = openpyxl.load_workbook(str(path), data_only=True, read_only=True)
    out = [f"FILE: {path.name} (XLSX, sheets={wb.sheetnames})"]
    for name in wb.sheetnames:
        ws = wb[name]
        out.append(f"\n--- [Sheet: {name}] ---")
        row_count = 0
        for r_idx, row in enumerate(ws.iter_rows(values_only=True), 1):
            if not any(v is not None for v in row):
                continue
            row_txt = " | ".join("" if v is None else str(v) for v in row[:20])
            if query:
                if query.lower() in row_txt.lower():
                    out.append(f"[{name}!R{r_idx}] {row_txt}")
            else:
                if row_count < 45:
                    out.append(f"R{r_idx}: {row_txt}")
            row_count += 1
        if not query and row_count > 45:
            out.append(f"... ({row_count} non-empty rows total; use python analyze_data.py {path.name} for full stats)")
    return "\n".join(out)[:max_chars]


def read_pptx(path: Path, page_spec: str | None, query: str | None, max_chars: int) -> str:
    import pptx

    prs = pptx.Presentation(str(path))
    total = len(prs.slides)
    indices = parse_page_range(page_spec, total) if page_spec else list(range(1, total + 1))
    out = [f"FILE: {path.name} (PPTX, {total} slides)"]
    for sno in indices:
        slide = prs.slides[sno - 1]
        texts = []
        for shape in slide.shapes:
            if shape.has_text_frame:
                t = shape.text_frame.text.strip()
                if t:
                    texts.append(t)
            if shape.has_table:
                for row in shape.table.rows:
                    texts.append(" | ".join(c.text.strip() for c in row.cells))
        if slide.has_notes_slide and slide.notes_slide.notes_text_frame:
            nt = slide.notes_slide.notes_text_frame.text.strip()
            if nt:
                texts.append(f"[Notes] {nt}")
        block = "\n".join(texts)
        if query:
            if query.lower() in block.lower():
                out.append(f"\n--- [Slide {sno}] ---\n{block}")
        else:
            out.append(f"\n--- [Slide {sno}/{total}] ---\n{block}")
    return "\n".join(out)[:max_chars]


def main() -> None:
    raw = sys.argv[1:]
    if not raw:
        print('Usage: python read_doc.py <file> [max_chars=12000] [--pages 1-5] [--search "<keyword>"]')
        sys.exit(1)

    page_spec = None
    query = None
    pos = []
    i = 0
    while i < len(raw):
        if raw[i] == "--pages" and i + 1 < len(raw):
            page_spec = raw[i + 1]
            i += 2
        elif raw[i] == "--search" and i + 1 < len(raw):
            query = raw[i + 1]
            i += 2
        else:
            pos.append(raw[i])
            i += 1

    path = Path(pos[0])
    if not path.exists():
        print(f"ERROR: File not found: {path}")
        sys.exit(1)
    max_chars = int(pos[1]) if len(pos) > 1 and pos[1].isdigit() else 12000
    ext = path.suffix.lower()

    if ext == ".pdf":
        print(read_pdf(path, page_spec, query, max_chars))
    elif ext == ".docx":
        print(read_docx(path, query, max_chars))
    elif ext in (".xlsx", ".xlsm"):
        print(read_xlsx(path, query, max_chars))
    elif ext == ".pptx":
        print(read_pptx(path, page_spec, query, max_chars))
    else:
        txt = path.read_text(encoding="utf-8", errors="replace")
        if query:
            hits = [f"L{idx}: {ln}" for idx, ln in enumerate(txt.splitlines(), 1) if query.lower() in ln.lower()]
            print(f"FILE: {path.name} | SEARCH '{query}': {len(hits)} matches\n" + "\n".join(hits[:80])[:max_chars])
        else:
            print(f"FILE: {path.name} ({len(txt)} chars)\n" + txt[:max_chars])


if __name__ == "__main__":
    main()
