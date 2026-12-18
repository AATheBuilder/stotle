"""Deterministic Chromium DOM, Layout, Overlap, Contrast, WebGL & Scroll QA Engine.

Used automatically inside `render.py` (0 extra browser launches) and directly as a CLI
for single-file web apps across Desktop (1280x800) + Mobile (390x844) viewports:

    python qa_design.py <file.html> [poster|webapp] [width] [height]

In `webapp` mode, also audits WebGL/Canvas health, scroll-trap locks, mid-scroll
stuck `opacity: 0` elements, and auto-saves `<stem>_qa_desktop.png` + `<stem>_qa_mobile.png`
so `python inspect_img.py <stem>_qa_desktop.png` works with 0 extra renders!
"""
import pathlib
import sys
from playwright.sync_api import sync_playwright

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

DOM_AUDIT_JS = r"""
({ width, height, mode }) => {
  const issues = [];

  // 1. Broken images
  document.querySelectorAll('img').forEach((img) => {
    if (img.complete && img.naturalWidth === 0 && (img.getAttribute('src') || '').trim()) {
      issues.push(`BROKEN IMG: ${img.getAttribute('src')}`);
    }
  });

  // 2. Horizontal scrollbar & Scroll-Trap checks on web apps
  const docEl = document.documentElement;
  const bodyEl = document.body;
  const docSW = Math.max(docEl.scrollWidth || 0, bodyEl ? bodyEl.scrollWidth : 0);
  const docSH = Math.max(docEl.scrollHeight || 0, bodyEl ? bodyEl.scrollHeight : 0);
  if (mode === 'webapp' && docSW > width + 4) {
    issues.push(`HORIZONTAL OVERFLOW (${width}px viewport): page scrollWidth=${docSW}px exceeds viewport by ${docSW - width}px`);
  }
  if (mode === 'webapp' && docSH > height * 1.35) {
    const htmlOY = getComputedStyle(docEl).overflowY;
    const bodyOY = bodyEl ? getComputedStyle(bodyEl).overflowY : 'visible';
    if (htmlOY === 'hidden' || bodyOY === 'hidden') {
      issues.push(`SCROLL TRAP: multi-section page (scrollHeight=${docSH}px) has overflow-y: hidden on html/body, preventing user scroll!`);
    }
  }

  // 2b. Canvas & WebGL Context Health Check
  document.querySelectorAll('canvas').forEach((cv, idx) => {
    const cs = getComputedStyle(cv);
    if (cs.display === 'none' || cs.visibility === 'hidden') return;
    if (cv.offsetParent === null && cs.position !== 'fixed') return; // Inside hidden inactive tab/slide
    const r = cv.getBoundingClientRect();
    if (r.width < 4 || r.height < 4) {
      issues.push(`COLLAPSED CANVAS (#${cv.id || idx}): rendered size is ${Math.round(r.width)}x${Math.round(r.height)}px`);
      return;
    }
    try {
      const gl = cv.getContext('webgl2') || cv.getContext('webgl');
      if (gl && typeof gl.isContextLost === 'function' && gl.isContextLost()) {
        issues.push(`WEBGL CONTEXT LOST on <canvas#${cv.id || idx}>`);
      }
    } catch (_) {}
  });

  // Helper: detect leaf text nodes (HTML + SVG <text>)
  const hasDirectText = (el) => {
    for (const n of el.childNodes) {
      if (n.nodeType === 3 && n.textContent.trim().length > 0) return true;
    }
    return false;
  };

  const parseRgb = (str) => {
    if (!str) return null;
    const m = str.match(/rgba?\(\s*([\d.]+)\s*,\s*([\d.]+)\s*,\s*([\d.]+)(?:\s[,/]?\s*([\d.]+)|(?:\s*[,/]\s*([\d.]+)))?\s*\)/i);
    if (!m) return null;
    const alphaRaw = m[4] !== undefined ? m[4] : m[5];
    return [Number(m[1]), Number(m[2]), Number(m[3]), alphaRaw === undefined ? 1 : Number(alphaRaw)];
  };

  const relLum = ([r, g, b]) => {
    const f = (c) => {
      const s = c / 255;
      return s <= 0.03928 ? s / 12.92 : Math.pow((s + 0.055) / 1.055, 2.4);
    };
    return 0.2126 * f(r) + 0.7152 * f(g) + 0.0722 * f(b);
  };

  const findEffectiveBg = (el) => {
    let cur = el;
    while (cur && cur.nodeType === 1) {
      const cs = getComputedStyle(cur);
      if (cs.backgroundImage && cs.backgroundImage !== 'none') return null; // gradient/image backdrop
      // Skip contrast guess if sitting transparently over a full-bleed <canvas> shader!
      if (cur.querySelector && cur.querySelector(':scope > canvas')) return null;
      const rgba = parseRgb(cs.backgroundColor);
      if (rgba && rgba[3] >= 0.75) return rgba;
      cur = cur.parentElement;
    }
    return null;
  };

  const textBoxes = [];
  const candidates = document.querySelectorAll('h1,h2,h3,h4,h5,h6,p,span,a,button,label,li,td,th,div,text');
  candidates.forEach((el) => {
    const tag = el.tagName.toLowerCase();
    if (tag !== 'text' && !hasDirectText(el)) return;
    const cs = getComputedStyle(el);
    if (cs.display === 'none' || cs.visibility === 'hidden' || Number(cs.opacity) < 0.22) return;
    if (el.getAttribute('aria-hidden') === 'true' || el.closest('[aria-hidden="true"], .cb-cmdk-backdrop:not(.cb-open), [hidden]')) return;

    const r = el.getBoundingClientRect();
    if (r.width < 3 || r.height < 3) return;
    const txt = (el.textContent || '').replace(/\s+/g, ' ').trim();
    if (!txt) return;
    const label = `${tag} "${txt.slice(0, 28)}"`;

    // Skip horizontal clipping false-positives inside intentional infinite marquees
    const inMarquee = !!el.closest('.cb-marquee-wrap, [data-marquee]');

    // Poster canvas edge clipping check
    if (mode === 'poster') {
      if (r.left < -2 || r.top < -2 || r.right > width + 3 || r.bottom > height + 3) {
        issues.push(
          `CLIPPED OFF-CANVAS: ${label} at [${Math.round(r.left)}, ${Math.round(r.top)}, ${Math.round(r.right)}, ${Math.round(r.bottom)}] outside ${width}x${height}`
        );
      }
    } else if (!inMarquee && (r.right > width + 4 || r.left < -4)) {
      issues.push(`CLIPPED HORIZONTALLY (${width}px): ${label} x=${Math.round(r.left)}..${Math.round(r.right)}`);
    }

    // Internal overflow truncation check on HTML elements
    if (tag !== 'text' && (cs.overflowX === 'hidden' || cs.overflowY === 'hidden')) {
      if (el.scrollHeight > el.clientHeight + 8 && cs.textOverflow !== 'ellipsis') {
        issues.push(`TEXT TRUNCATED VERTICALLY: ${label} (scrollHeight=${el.scrollHeight} > clientHeight=${el.clientHeight})`);
      }
    }

    // Contrast check (when sitting on a solid CSS background without gradient text clip)
    if (tag !== 'text' && cs.webkitBackgroundClip !== 'text' && cs.backgroundClip !== 'text') {
      const fg = parseRgb(cs.color);
      const bg = findEffectiveBg(el);
      if (fg && fg[3] >= 0.75 && bg) {
        const l1 = relLum(fg);
        const l2 = relLum(bg);
        const ratio = (Math.max(l1, l2) + 0.05) / (Math.min(l1, l2) + 0.05);
        const fontPx = parseFloat(cs.fontSize) || 16;
        const minRatio = fontPx >= 24 ? 2.6 : 3.4;
        if (ratio < minRatio) {
          issues.push(`LOW CONTRAST (${ratio.toFixed(1)}:1): ${label}`);
        }
      }
    }

    if (!inMarquee) {
      textBoxes.push({ el, r, label });
    }
  });

  // 2c. Mobile Tap Target Check (390px viewport)
  if (mode === 'webapp' && width <= 480) {
    let crampedCount = 0;
    document.querySelectorAll('button, [role="button"]').forEach((btn) => {
      if (crampedCount >= 3) return;
      const cs = getComputedStyle(btn);
      if (cs.display === 'none' || cs.visibility === 'hidden' || Number(cs.opacity) < 0.2 || btn.closest('[hidden], .cb-cmdk-backdrop')) return;
      const r = btn.getBoundingClientRect();
      if (r.width > 0 && r.height > 0 && (r.height < 26 || r.width < 26)) {
        const lbl = (btn.textContent || btn.getAttribute('aria-label') || 'button').trim().slice(0, 20);
        issues.push(`TINY MOBILE TAP TARGET: "${lbl}" is ${Math.round(r.width)}x${Math.round(r.height)}px (aim for >= 36px height)`);
        crampedCount++;
      }
    });
  }

  // 3. Pairwise text-on-text collision check
  let overlapCount = 0;
  for (let i = 0; i < textBoxes.length && overlapCount < 5; i++) {
    for (let j = i + 1; j < textBoxes.length && overlapCount < 5; j++) {
      const A = textBoxes[i];
      const B = textBoxes[j];
      if (A.el.contains(B.el) || B.el.contains(A.el)) continue;
      // Ignore fixed navbar overlapping scrolled content beneath it
      const posA = getComputedStyle(A.el.closest('nav, header') || A.el).position;
      const posB = getComputedStyle(B.el.closest('nav, header') || B.el).position;
      if ((posA === 'fixed' || posA === 'sticky') !== (posB === 'fixed' || posB === 'sticky')) continue;

      const ix = Math.min(A.r.right, B.r.right) - Math.max(A.r.left, B.r.left);
      const iy = Math.min(A.r.bottom, B.r.bottom) - Math.max(A.r.top, B.r.top);
      if (ix > 6 && iy > 5) {
        const inter = ix * iy;
        const minArea = Math.min(A.r.width * A.r.height, B.r.width * B.r.height);
        if (inter > minArea * 0.18) {
          issues.push(
            `TEXT OVERLAP: ${A.label} (y=${Math.round(A.r.top)}..${Math.round(A.r.bottom)}) collides with ${B.label} (y=${Math.round(B.r.top)}..${Math.round(B.r.bottom)})`
          );
          overlapCount++;
        }
      }
    }
  }

  // 4. SVG Craft Density, Letterbox Fit & Anti-Clip-Art check
  let svgShapes = 0;
  let hasLargeSvg = false;
  const hasCanvas = document.querySelectorAll('canvas').length > 0;
  const hasProceduralSdk = !!(window.Craft || window.Carbon || window.rough || window.p5 || window.THREE || window.Chart || window.mermaid);

  document.querySelectorAll('svg').forEach((svg) => {
    const sr = svg.getBoundingClientRect();
    if (sr.width >= 220 && sr.height >= 220) {
      hasLargeSvg = true;
      svgShapes += svg.querySelectorAll('path,circle,rect,line,polygon,polyline,ellipse').length;

      // Check viewBox aspect ratio mismatch causing letterbox bars (posters only)
      if (mode === 'poster') {
        const vb = svg.getAttribute('viewBox');
        const par = (svg.getAttribute('preserveAspectRatio') || '').toLowerCase();
        if (vb && !par.includes('slice') && !par.includes('none')) {
          const nums = vb.trim().split(/[\s,]+/).map(Number);
          if (nums.length === 4 && nums[2] > 0 && nums[3] > 0) {
            const vbRatio = nums[2] / nums[3];
            const boxRatio = sr.width / sr.height;
            if (Math.abs(vbRatio - boxRatio) / boxRatio > 0.05) {
              issues.push(
                `SVG LETTERBOX GAP: <svg> viewBox ratio (${vbRatio.toFixed(2)}) != container ratio (${boxRatio.toFixed(2)}), leaving empty bars — add preserveAspectRatio="xMidYMid slice" to <svg> or match viewBox dimensions`
              );
            }
          }
        }
      }

      // Check if any HTML text element straddles the top or bottom border of this <svg> (posters only)
      if (mode === 'poster') {
        textBoxes.forEach((tb) => {
          if (tb.el.tagName.toLowerCase() === 'text' || svg.contains(tb.el)) return;
          const horizOverlap = Math.min(tb.r.right, sr.right) - Math.max(tb.r.left, sr.left);
          if (horizOverlap > 20) {
            const straddlesTop = tb.r.top < sr.top + 3 && tb.r.bottom > sr.top - 1;
            const straddlesBot = tb.r.top < sr.bottom + 1 && tb.r.bottom > sr.bottom - 3;
            if (straddlesTop || straddlesBot) {
              issues.push(
                `TEXT STRADDLES ARTWORK EDGE: ${tb.label} (y=${Math.round(tb.r.top)}..${Math.round(tb.r.bottom)}) crosses <svg> border (y=${Math.round(straddlesTop ? sr.top : sr.bottom)}) — increase grid gap or margin`
              );
            }
          }
        });
      }

      // Catch hand-coded primitive clip-art on posters when procedural SDK was skipped
      if (mode === 'poster' && !hasCanvas && !hasProceduralSdk) {
        const ellipses = svg.querySelectorAll('ellipse').length;
        issues.push(
          `CLIP-ART SVG WARNING: Poster <svg> did not load <script src="libs/craft.js"></script>` +
          (ellipses >= 2 ? ` and uses ${ellipses} raw <ellipse> shapes` : '') +
          ` — NEVER hand-draw <ellipse>/<rect> cartoon animals, clouds, stick-trees, or triangle-roof houses! Load libs/craft.js and compose editorial printmaking with Craft.ridgeLines(), Craft.contours(), Craft.foliageBranch(), Craft.fieldRows(), Craft.halftone(), Craft.tornEdge(), and Craft.defs() #bc-grain`
        );
      }
    }
  });
  if (mode === 'poster' && hasLargeSvg && !hasCanvas && svgShapes < 12) {
    issues.push(
      `SPARSE SVG (${svgShapes} shapes): artwork looks minimal/flat — enrich with Craft.ridgeLines(), Craft.contours(), Craft.foliageBranch(), Craft.fieldRows(), Craft.guilloche(), or Craft.defs() grain`
    );
  }

  const fontsCount = document.fonts ? document.fonts.size : 0;
  return { issues, fontsCount, svgShapes, hasCanvas, textCount: textBoxes.length, docSH };
}
"""

MID_SCROLL_CHECK_JS = r"""
() => {
  const stuck = [];
  document.querySelectorAll('section, h1, h2, h3').forEach((el) => {
    if (stuck.length >= 3) return;
    if (el.closest('[hidden], .cb-cmdk-backdrop')) return;
    const r = el.getBoundingClientRect();
    if (r.height > 12 && r.top >= 40 && r.bottom <= window.innerHeight - 20) {
      const cs = getComputedStyle(el);
      if (cs.display !== 'none' && cs.visibility !== 'hidden' && Number(cs.opacity) < 0.08) {
        const lbl = (el.textContent || el.tagName).replace(/\s+/g, ' ').trim().slice(0, 32);
        stuck.push(`STUCK INVISIBLE ON SCROLL: <${el.tagName.toLowerCase()}> "${lbl}" has opacity=${cs.opacity} even when scrolled into viewport — use Carbon.reveal() / data-reveal instead of broken scroll triggers!`);
      }
    }
  });
  return stuck;
}
"""


def audit_loaded_page(page, width: int, height: int, mode: str = "poster", js_errors: list[str] | None = None) -> dict:
    res = page.evaluate(DOM_AUDIT_JS, {"width": width, "height": height, "mode": mode})
    all_issues = []
    for err in (js_errors or []):
        all_issues.append(f"JS RUNTIME ERROR: {err}")
    all_issues.extend(res.get("issues", []))

    # On multi-section webapps, test mid-page scroll to catch stuck opacity:0 scroll triggers!
    if mode == "webapp" and res.get("docSH", 0) > height * 1.4:
        try:
            page.evaluate("() => window.scrollTo(0, Math.floor(document.documentElement.scrollHeight * 0.45))")
            page.wait_for_timeout(240)
            stuck_issues = page.evaluate(MID_SCROLL_CHECK_JS)
            all_issues.extend(stuck_issues or [])
            page.evaluate("() => window.scrollTo(0, 0)")
        except Exception:
            pass

    res["issues"] = all_issues
    res["passed"] = len(all_issues) == 0
    return res


def format_qa_summary(qa: dict, label: str = "QA") -> str:
    if qa["passed"]:
        extras = []
        if qa.get("hasCanvas"):
            extras.append("WebGL/Canvas active")
        if qa.get("svgShapes"):
            extras.append(f"{qa['svgShapes']} SVG shapes")
        suffix = (", " + ", ".join(extras)) if extras else ""
        return f"{label} PASS: 0 overlaps, 0 clipping, 0 JS errors, {qa.get('fontsCount', 0)} font faces{suffix}"
    lines = [f"{label} WARNINGS ({len(qa['issues'])} found — fix before final delivery):"]
    for it in qa["issues"][:8]:
        lines.append(f"  - {it}")
    return "\n".join(lines)


def main() -> None:
    if len(sys.argv) < 2:
        print("Usage: python qa_design.py <file.html> [poster|webapp] [width] [height]", file=sys.stderr)
        sys.exit(2)

    base = pathlib.Path(__file__).resolve().parent
    html_path = (base / sys.argv[1]).resolve()
    if not str(html_path).startswith(str(base)) or not html_path.exists():
        print(f"Error: file not found inside Generations: {sys.argv[1]}", file=sys.stderr)
        sys.exit(1)

    mode = sys.argv[2].lower() if len(sys.argv) > 2 and sys.argv[2].lower() in ("poster", "webapp") else "webapp"
    stem = html_path.stem

    with sync_playwright() as p:
        browser = p.chromium.launch(
            args=[
                "--use-gl=angle",
                "--use-angle=d3d11",
                "--enable-webgl",
                "--ignore-gpu-blocklist",
            ]
        )
        if mode == "poster":
            w = int(sys.argv[3]) if len(sys.argv) > 3 else 1080
            h = int(sys.argv[4]) if len(sys.argv) > 4 else 1350
            viewports = [(f"Poster {w}x{h}", w, h, "poster", None)]
        else:
            viewports = [
                ("Desktop 1280x800", 1280, 800, "webapp", html_path.parent / f"{stem}_qa_desktop.png"),
                ("Mobile 390x844", 390, 844, "webapp", html_path.parent / f"{stem}_qa_mobile.png"),
            ]

        any_fail = False
        saved_snaps: list[str] = []
        for title, w, h, m, snap_path in viewports:
            js_errs: list[str] = []
            page = browser.new_page(viewport={"width": w, "height": h})
            page.on("pageerror", lambda exc, bucket=js_errs: bucket.append(str(exc).splitlines()[0][:180]))
            page.goto(html_path.as_uri(), wait_until="load")
            try:
                page.wait_for_load_state("networkidle", timeout=2500)
            except Exception:
                pass
            page.evaluate("() => document.fonts ? document.fonts.ready : Promise.resolve()")
            page.wait_for_timeout(240)
            if snap_path is not None:
                try:
                    page.screenshot(path=str(snap_path))
                    saved_snaps.append(snap_path.name)
                except Exception:
                    pass
            qa = audit_loaded_page(page, w, h, mode=m, js_errors=js_errs)
            print(format_qa_summary(qa, label=f"[{title}]"))
            if not qa["passed"]:
                any_fail = True
            page.close()
        browser.close()

    if saved_snaps:
        print(f"[QA Snapshots saved: {', '.join(saved_snaps)} — optional vision check: python inspect_img.py {saved_snaps[0]}]")

    if any_fail:
        sys.exit(0)  # Exit 0 so LLM reads warnings cleanly without treating render as crashed


if __name__ == "__main__":
    main()
