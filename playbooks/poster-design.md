# Social Posts, Carousels, Posters & Brand Visuals Playbook

Use this playbook whenever creating **Instagram / LinkedIn / X social posts, multi-slide swipe carousels, launch announcements, editorial posters, album covers, or generative brand visuals**. (For deep vector math helpers, see the svg-craft playbook too.) Do NOT read `libs/*.js` source files.

### On-Demand Submodules (load ONLY when Studio `make.py` below isn't enough)
- `read_playbook(name="poster-design", section="custom-html-posters")` — Hand-coded HTML posters with WebGL `Carbon.shader`, `Three.js` 3D sculptures, `Craft.*` printmaking, 5 art directions, and `render.py`.
- `read_playbook(name="poster-design", section="custom-carousels")` — Bespoke hand-coded HTML carousels (`render_carousel.py`) with code cards, diagrams, or `Craft.sparkline` charts.

---

## 0. DEFAULT ROUTE: Studio spec -> `make.py` (use this first, for almost every post, poster and carousel)
Studio is a finished design engine. You write a short JSON spec (words, layout, theme, photo); it does the grid, type sizes, text fitting (never splits or spills words), colour, grain and QA. It looks far better than hand-written HTML. Only load the submodules above when the brief needs something Studio cannot do (shader art, 3D, printmaking, a chart).

**Steps**
1. If the design needs a photo, make one first with `generate_image` (no text in the picture) and note its `/gen/....png` path.
2. `write_file` a spec, e.g. `harvest.json`, in the toolkit folder.
3. `run_command`: `python make.py harvest.json` -> prints `/gen/harvest.png` (carousel: `/gen/harvest_1.png` ... plus `/gen/harvest_sheet.png`).
4. If it prints `CHECK:` lines, fix the spec (usually: shorter words) and run again. Look at the PNG once with `python inspect_img.py harvest.png` if unsure.
5. Reply with `![Design](/gen/harvest.png)` (carousel: every slide, or the sheet) and one line about the idea. Don't list design features.

**Post spec** (`"kind":"post"`)
```json
{"kind":"post","layout":"event","theme":"forest","size":"portrait",
 "brand":{"name":"Oakfield Market","mark":"petals"},"tag":"Weekend market",
 "photo":"/gen/img_1797000000_1_abc123.png",
 "date":{"day":"6","month":"June","weekday":"Saturday"},
 "eyebrow":"All day","title":"The *Harvest* Fair","text":"Forty local growers, bakers and makers under one roof.",
 "details":["Open: 9am to 4pm","Where: Oakfield Hall","Entry: £3"],
 "cta":"Get tickets","url":"oakfield.market"}
```
- `size`: portrait 1080x1350 (Instagram default), square, story 1080x1920, landscape 1200x630 (LinkedIn/X link), wide 1920x1080.
- `layout`:
  - `hero` full-bleed photo, words at the bottom. Best default when there is a photo.
  - `type` the headline IS the picture. Best default with no photo.
  - `split` photo panel + text panel.
  - `event` big date + photo, for gigs, launches, webinars. Uses `date`.
  - `stat` one huge number: `value` ("82%", "£4.2m"), `title` says what it means, `source`.
  - `quote` uses `quote`, `author`, `role`, optional round `photo`.
  - `list` numbered `items` (max 6): strings or `{"title","text"}`.
  - `product` cut-out product photo on a glow, with `price` and `features` chips.
- `theme`: midnight (dark tech), paper (warm editorial serif), swiss (bold grotesk on grid), noir (luxury serif, gold), pop (playful colour), velvet (nightlife, plum and amber), forest (nature, organic), arctic (clean fintech/SaaS), bold (condensed uppercase, sport/streetwear), sunset (warm gradient). Override colour with `"accent":"#hex"` to match a brand. **Always ask the user for their brand colours via `ask_questions` first if they haven't specified colours**, rather than silently picking a default theme.
- Use ONLY facts from the user's brief. Never invent a URL, price, date, address, button text or statistic: leave out `cta`, `url`, `details` or `source` the user did not give. The values in the example above are not real.
- Words: wrap ONE key word of the title in `*stars*` for the accent colour. Title max ~7 words; `text` one sentence; `details` as `"Label: value"` (max 4). Fewer words = bigger, better type.
- `brand.mark`: chevron, orbit, stack, grid, petals, spark, wave, hex, monogram, arch, or none.
- Optional: `photoPosition` ("50% 30%" to keep faces in frame), `background` (mesh, grid, blobs, vignette, paper, grain), `"grain":false`.

**Carousel spec** (`"kind":"carousel"`): shared `theme`, `brand`, `size`, then `"slides":[ ... ]`, each slide a post spec (any layout). Numbering and "SWIPE ->" are automatic. Good shape: 1 hook (`type`), 2-4 value slides (`stat`, `list`, `quote`, `split`), last slide CTA (`type` with `cta` + `url`). Display ALL slides consecutively in your reply (`![Slide 1](/gen/x_1.png)` `![Slide 2](/gen/x_2.png)` ...) so Stotle renders them as a swipeable carousel.

## Learned Rules (From Past Work)
- For how-to carousels use a dark editorial look: near-black background with warm amber accents, Fraunces headlines + IBM Plex Mono kickers, subtle grain overlay, and macro product photography as the visual anchor across slides.
- For light-mode carousel variants, use a warm cream paper background (#faf6ee) with subtle grain, espresso-brown text, and a darker amber accent (~#a86210) so kickers and badges keep readable contrast; flip CTA badges to dark-on-light for punch.
- When cloning a reference design, sample its exact colors from the source image first (sample_colors.py pattern), render at 2x device_scale_factor then downscale for crisp type, normalize all icon stroke-widths to one value, and run the critique loop (render -> measure -> auto-tune -> re-render) until metrics converge.
- Run every design task as a five-role pipeline: (1) Art director — set visual direction, creative identity, palette source and one memorable idea before any code; (2) Designer — define typography pairing, composition grid, depth (shadows, layering) and exact colours, sampled from a reference image when one exists; (3) Developer — implement as HTML/SVG with consistent micro-systems (one icon stroke weight, one pill style, one shadow recipe); (4) Visual critic — screenshot the render and list concrete weaknesses (contrast, clipping, hierarchy, monotony); (5) Refinement — fix each weakness and re-render until the defined quality threshold passes: 0 QA warnings, converged critique-loop metrics across 2 consecutive passes, and every slide sharing one visual system.
- Quality threshold for delivery: a design ships only when (a) DOM QA reports 0 overlaps/clipping/JS errors on every slide, (b) critique-loop metrics (card geometry, shadow softness, row density) are identical across two consecutive passes, and (c) muted/secondary text passes AA contrast against its actual background. Never declare done on a single render.
- Hero numbers: tighten tracking to -0.055em or more so multi-digit stats read as one solid block, and add a colored drop-shadow glow (filter:drop-shadow) so the number lifts off the background. Footer CTA lines: uppercase, weight 600, gradient-clipped text — never italic serif for actionable lines.
- When a design is rated ~95% against a reference, run a gap pass before delivery: list the remaining 5% explicitly (e.g. optical kerning of hero digits, glow bleed into subtext, footer voice), fix each one, and re-measure — do not ship on "good enough".
- Mandatory Creative Intelligence Preflight before any design: (1) classify the brief into a category; (2) select sources from 21st.dev, Dribbble, Behance, Awwwards, Mobbin, Land-book; (3) fetch and visually inspect 3-5 references via browser+screenshots (quick mode) or 5-10 (studio mode); (4) extract principles across 7 axes: typography/hierarchy, composition/spacing, colour/contrast, depth/lighting/texture, component styling, brand personality, visual storytelling; (5) establish an original direction informed by refs without copying; (6) render; (7) score output against rubric (Visual impact 20, Professional quality 20, Originality 15, Brand consistency 15, Readability 15, Composition 15); (8) refine if <85/100, max 2 cycles. Use `python preflight.py <category> [quick|studio]` to generate the source plan; cache fetched text in refs/<category>/ to avoid repeated browsing.
- After every render, run an Optical Design Intelligence pass before delivery: check optical alignment (round shapes and pointed letters overhang the grid slightly — align optically, not mathematically; optical kerning on hero digits and headlines), negative space (deliberate breathing room around the hero element, no accidental gaps or cramped clusters), visual balance (weight distribution across the composition, not just centered symmetry), typography scale (consistent modular scale, no orphaned near-identical sizes), safe margins (64–84px honored optically, accounting for glyph sidebearings), proportional relationships (photo-to-text, headline-to-subhead ratios feel intentional), depth realism (shadows follow one consistent light source, blur radii scale with object size), and effect discipline (every gradient, glow, shadow and texture earns its place — kill decoration that adds no hierarchy).
- Never treat passing technical QA (0 warnings, no overlap, AA contrast) as design quality: a layout can be technically flawless and aesthetically mediocre. Add a senior-creative-director critique step after QA that judges the design against exceptional standards — does the composition have one memorable idea, is the hierarchy obvious at a glance from arm's length, does it look like a world-class agency made it? Explicitly challenge your own creative decisions (palette, layout choice, type pairing) and re-render if any answer is weak, rather than validating the first result.
- Balance and proportion rules: judge visual weight (size × darkness × density), not element counts — a small dark block can outweigh a large light one. Use intentional asymmetry over centered-everything when the composition allows; anchor the hero element off-center and let secondary elements counterweight it. Keep proportional relationships on a clear scale (e.g. headline ≈ 4–6× subhead, eyebrow ≈ ⅓ of body) so ratios read as deliberate.
- OPTICAL DESIGN INTELLIGENCE LAYER v1 — apply on every render: (1) Optical alignment: align by eye not bounding box; round shapes (O,C) and points (A,V) overhang the grid; optical kerning on hero digits and headlines. (2) Negative space: breathing room around the hero is deliberate; fix accidental gaps and cramped clusters. (3) Visual balance: weight = size × darkness × density; a small dark block outweighs a large light one; asymmetry + counterweight beats centered-everything. (4) Typography: one modular scale, no orphaned near-identical sizes; headline ≈ 4–6× subhead, eyebrow ≈ ⅓ body. (5) Safe margins: 64–84px padding honored optically (sidebearings); in motion, margins hold through the whole animation. (6) Proportion: photo-to-text and type ratios read as intentional, not default. (7) Depth realism: one consistent light source everywhere; shadow blur scales with object size; parallax layers don't fight each other. (8) Effect discipline: every gradient, glow, shadow, grain must earn its place by adding hierarchy; cut decorative noise. CORE RULE: Technical QA ≠ design quality — 0 warnings + AA contrast is only the floor. After QA runs a Senior Creative Director critique: one memorable idea? hierarchy obvious at arm's length? would a world-class agency sign this? Challenge own decisions, don't validate them; weak answer → re-render, don't ship "good enough". PIPELINE: render → tech QA → optical pass → CD critique → at most ONE refinement render, then ship and tell the user honestly what is still weak.
