# Poster Design Submodule: Custom Hand-Coded Multi-Slide Carousels (`render_carousel.py`)

Load this submodule ONLY when a carousel requires custom per-slide code diagrams, `Craft.sparkline` telemetry charts, or optical WebGL shaders that Studio `make.py` `"kind":"carousel"` JSON specs cannot express.

---

Whenever asked for a bespoke hand-coded **carousel, slide deck post, Instagram/LinkedIn swipe thread, or multi-card breakdown** (3–6 slides, `1080×1350` each):
1. Author ALL slides inside **one single HTML file** using `<section class="slide" data-slide>` elements (`width: 1080px; height: 1350px; padding: 76px; display: flex; flex-direction: column; justify-content: space-between; box-sizing: border-box; overflow: hidden;`).
2. **Cross-Slide Agency Craft:**
   - Keep a consistent top masthead (`BRAND // TOPIC` left, `01 / 05` tabular counter right) and bottom swipe cue (`SWIPE →` on slides `1..N-1`, crisp CTA badge on slide `N`).
   - Vary internal slide layouts intentionally so slides don't look repetitive:
     - *Slide 1 (Hook Cover):* Oversized headline (`76–96px`) + bold optical shader / `Craft.*` visual centerpiece.
     - *Slides 2..N-1 (Value / Proof / Architecture):* Big numbered insight, visual diagram / code card / `Craft.sparkline` chart, or 2×2 tactile bento comparison.
     - *Slide N (Summary / Action):* Recap checklist + high-contrast CTA card.
3. Export & QA every slide + stitched overview sheet in **one command**:
   `python render_carousel.py deck.html brand_slide 1080 1350`
   - Fix any `[Slide k]` `CAROUSEL DOM QA WARNINGS` immediately!
   - Optionally run `python inspect_img.py brand_slide_sheet.png` once to check pacing & typography across the whole deck.
   - For photo-led carousels, make at most 3 photos and reuse them with different crops (`object-position`) across slides.
4. **Display ALL slides in your reply** (`![Slide 1](/gen/brand_slide_1.png)` `![Slide 2](/gen/brand_slide_2.png)` ...) — Stotle groups consecutive images into a **swipeable carousel** in the chat, so put the slide images one after another with nothing between them.
