#!/usr/bin/env python3
"""
Export any HTML document (report, proposal, pentest report, executive deck, invoice)
to a pixel-perfect, print-ready A4 or Letter PDF using headless Chromium (Playwright).

Usage:
  python export_pdf.py <in.html> <out.pdf> [format=A4|Letter] [landscape=0|1]
"""

import os
import sys
from pathlib import Path
from playwright.sync_api import sync_playwright


def main() -> None:
    if len(sys.argv) < 3:
        print("Usage: python export_pdf.py <in.html> <out.pdf> [format=A4|Letter] [landscape=0|1]")
        sys.exit(1)

    in_path = Path(sys.argv[1]).resolve()
    out_path = Path(sys.argv[2]).resolve()
    fmt = sys.argv[3] if len(sys.argv) > 3 else "A4"
    landscape = (sys.argv[4] in ("1", "true", "True", "landscape")) if len(sys.argv) > 4 else False

    if not in_path.exists():
        print(f"ERROR: Input file not found: {in_path}")
        sys.exit(1)

    out_path.parent.mkdir(parents=True, exist_ok=True)
    file_url = in_path.as_uri()

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        page = browser.new_page(viewport={"width": 1280, "height": 900})
        page.goto(file_url, wait_until="networkidle")
        page.emulate_media(media="print")
        page.pdf(
            path=str(out_path),
            format=fmt,
            landscape=landscape,
            print_background=True,
            prefer_css_page_size=True,
            margin={"top": "14mm", "right": "14mm", "bottom": "16mm", "left": "14mm"},
        )
        browser.close()

    kb = out_path.stat().st_size // 1024
    rel = sys.argv[2].replace("\\", "/")
    print(f"OK: Exported PDF {rel} ({kb} KB, format={fmt}, landscape={landscape})")
    print(f"Download link in chat: [Download PDF Report](/gen/{rel})")


if __name__ == "__main__":
    main()
