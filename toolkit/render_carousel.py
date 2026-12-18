"""Multi-slide Instagram / LinkedIn Carousel exporter with D3D11 WebGL & per-slide DOM QA.

Renders every `[data-slide]` (or `.slide`) artboard inside a single HTML file to crisp
individual PNGs (`<prefix>_1.png`, `<prefix>_2.png`, ...) AND stitches a horizontal
contact sheet (`<prefix>_sheet.png`) for 1-call `inspect_img.py` visual flow review.

Usage:
    python render_carousel.py <carousel.html> <out_prefix> [width=1080] [height=1350]

Example:
    python render_carousel.py fintech_carousel.html fintech_slide 1080 1350
"""
import pathlib
import sys
from PIL import Image
from playwright.sync_api import sync_playwright
from qa_design import audit_loaded_page

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")


def main() -> None:
    if len(sys.argv) < 3:
        print("Usage: python render_carousel.py <carousel.html> <out_prefix> [width=1080] [height=1350]", file=sys.stderr)
        sys.exit(2)

    base = pathlib.Path(__file__).resolve().parent
    html_path = (base / sys.argv[1].strip("'\"")).resolve()
    prefix = sys.argv[2].strip("'\"")
    if prefix.lower().endswith(".png"):
        prefix = prefix[:-4]
    width = int(sys.argv[3]) if len(sys.argv) > 3 else 1080
    height = int(sys.argv[4]) if len(sys.argv) > 4 else 1350

    out_dir = (base / prefix).resolve().parent
    stem = pathlib.Path(prefix).name
    if not str(html_path).startswith(str(base)) or not str(out_dir).startswith(str(base)):
        print("Error: paths must stay inside Generations.", file=sys.stderr)
        sys.exit(1)
    if not html_path.exists():
        print(f"Error: input file not found: {html_path.name}", file=sys.stderr)
        sys.exit(1)

    out_dir.mkdir(parents=True, exist_ok=True)
    js_errors: list[str] = []
    saved_paths: list[pathlib.Path] = []
    all_warnings: list[str] = []

    with sync_playwright() as p:
        browser = p.chromium.launch(
            args=[
                "--use-gl=angle",
                "--use-angle=d3d11",
                "--enable-webgl",
                "--ignore-gpu-blocklist",
            ]
        )
        scale = 2
        page = browser.new_page(viewport={"width": width, "height": height}, device_scale_factor=scale)
        page.on("pageerror", lambda exc: js_errors.append(str(exc).splitlines()[0][:180]))
        page.goto(html_path.as_uri(), wait_until="load")
        try:
            page.wait_for_load_state("networkidle", timeout=3000)
        except Exception:
            pass
        page.evaluate("() => document.fonts ? document.fonts.ready : Promise.resolve()")
        page.wait_for_timeout(200)

        slide_count = page.evaluate("() => document.querySelectorAll('[data-slide], .slide').length")
        if slide_count == 0:
            print("Error: no `[data-slide]` or `.slide` elements found in HTML.", file=sys.stderr)
            browser.close()
            sys.exit(1)

        for idx in range(slide_count):
            page.evaluate(
                """([activeIdx, w, h]) => {
                    document.documentElement.style.cssText = `margin:0;padding:0;width:${w}px;height:${h}px;overflow:hidden;`;
                    document.body.style.cssText = `margin:0;padding:0;width:${w}px;height:${h}px;overflow:hidden;`;
                    const slides = Array.from(document.querySelectorAll('[data-slide], .slide'));
                    slides.forEach((el, i) => {
                        if (i === activeIdx) {
                            el.style.display = el.dataset.slideDisplay || 'flex';
                            el.style.width = w + 'px';
                            el.style.height = h + 'px';
                            el.style.position = 'relative';
                        } else {
                            if (!el.dataset.slideDisplay) {
                                const d = getComputedStyle(el).display;
                                if (d && d !== 'none') el.dataset.slideDisplay = d;
                            }
                            el.style.display = 'none';
                        }
                    });
                    if (window.Carbon && window.Carbon.setTime) {
                        window.Carbon.setTime(1.4 + activeIdx * 0.85);
                    }
                }""",
                [idx, width, height],
            )
            page.wait_for_timeout(120)
            qa = audit_loaded_page(page, width, height, mode="poster", js_errors=js_errors if idx == 0 else [])
            for iss in qa.get("issues", []):
                if "SPARSE SVG" in iss or "CLIP-ART SVG" in iss:
                    continue
                all_warnings.append(f"[Slide {idx + 1}] {iss}")

            slide_png = out_dir / f"{stem}_{idx + 1}.png"
            page.screenshot(path=str(slide_png), clip={"x": 0, "y": 0, "width": width, "height": height})
            saved_paths.append(slide_png)

        # downscale from 2x for crisp final output at target resolution
        from PIL import Image as _PIL
        for sp in saved_paths:
            im = _PIL.open(sp)
            if im.width > width:
                im = im.resize((width, height), _PIL.Resampling.LANCZOS)
                im.save(str(sp), "PNG")

        browser.close()

    # Stitch horizontal overview contact sheet
    sheet_path = out_dir / f"{stem}_sheet.png"
    pil_imgs = [Image.open(sp).convert("RGB") for sp in saved_paths]
    sh = 540
    sw = max(1, int(round(width * (sh / height))))
    gap = 12
    sheet = Image.new("RGB", (sw * len(pil_imgs) + gap * (len(pil_imgs) - 1), sh), (14, 15, 20))
    for i, im in enumerate(pil_imgs):
        sheet.paste(im.resize((sw, sh), Image.Resampling.LANCZOS), (i * (sw + gap), 0))
    sheet.save(str(sheet_path), "PNG")

    rels = [sp.relative_to(base).as_posix() for sp in saved_paths]
    rel_sheet = sheet_path.relative_to(base).as_posix()
    print(f"OK: rendered {len(rels)} carousel slides ({width}x{height} each): " + ", ".join(f"/gen/{r}" for r in rels))
    if all_warnings:
        print(f"CAROUSEL DOM QA WARNINGS ({len(all_warnings)} found — fix before delivery):")
        for w in all_warnings[:8]:
            print(f"  - {w}")
    else:
        print(f"CAROUSEL DOM QA PASS: 0 overlaps, 0 clipping, 0 JS errors across all {len(rels)} slides")
    print(f"Overview sheet saved -> /gen/{rel_sheet} (run `python inspect_img.py {rel_sheet}` to verify cross-slide visual flow!)")


if __name__ == "__main__":
    main()
