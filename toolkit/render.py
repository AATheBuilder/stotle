"""Fast HTML/SVG/WebGL -> PNG renderer with hardware D3D11 WebGL & DOM QA.

Usage:
    python render.py <input.html> <output.png> [width=1080] [height=1350] [scale=1]

Examples:
    python render.py ripe_fable_poster.html ripe_fable_poster.png 1080 1350
    python render.py social_card.html social_card.png 1080 1350 2
"""
import pathlib
import sys
from playwright.sync_api import sync_playwright
from qa_design import audit_loaded_page, format_qa_summary

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")


def main() -> None:
    if len(sys.argv) < 3:
        print("Usage: python render.py <input.html> <output.png> [width=1080] [height=1350] [scale=1]", file=sys.stderr)
        sys.exit(2)

    base = pathlib.Path(__file__).resolve().parent
    html_path = (base / sys.argv[1]).resolve()
    png_path = (base / sys.argv[2]).resolve()
    width = int(sys.argv[3]) if len(sys.argv) > 3 else 1080
    height = int(sys.argv[4]) if len(sys.argv) > 4 else 1350
    scale = float(sys.argv[5]) if len(sys.argv) > 5 else 1.0

    # Enforce sandbox inside Generations
    if not str(html_path).startswith(str(base)) or not str(png_path).startswith(str(base)):
        print("Error: paths must stay inside Generations.", file=sys.stderr)
        sys.exit(1)
    if not html_path.exists():
        print(f"Error: input file not found: {html_path.name}", file=sys.stderr)
        sys.exit(1)

    png_path.parent.mkdir(parents=True, exist_ok=True)
    js_errors: list[str] = []

    with sync_playwright() as p:
        browser = p.chromium.launch(
            args=[
                "--use-gl=angle",
                "--use-angle=d3d11",
                "--enable-webgl",
                "--ignore-gpu-blocklist",
            ]
        )
        page = browser.new_page(viewport={"width": width, "height": height}, device_scale_factor=scale)
        page.on("pageerror", lambda exc: js_errors.append(str(exc).splitlines()[0][:180]))
        page.goto(html_path.as_uri(), wait_until="load")
        try:
            page.wait_for_load_state("networkidle", timeout=3000)
        except Exception:
            pass
        page.evaluate("() => document.fonts ? document.fonts.ready : Promise.resolve()")
        page.evaluate("() => { if (window.Carbon && window.Carbon.setTime) window.Carbon.setTime(1.8); }")
        page.wait_for_timeout(220)
        qa = audit_loaded_page(page, width, height, mode="poster", js_errors=js_errors)
        page.screenshot(path=str(png_path), clip={"x": 0, "y": 0, "width": width, "height": height})
        browser.close()

    size_kb = png_path.stat().st_size / 1024.0
    rel = png_path.relative_to(base).as_posix()
    print(f"OK: rendered {rel} ({width}x{height} @{scale:g}x, {size_kb:.1f} KB) -> /gen/{rel}")
    print(format_qa_summary(qa, label="DOM QA"))


if __name__ == "__main__":
    main()
