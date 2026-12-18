# SVG, Vector Illustration & Generative Diagram Playbook

Use this playbook whenever asked for an SVG illustration, logo/emblem, architectural/isometric diagram, poster centerpiece, or vector artwork.

## 0. LOGOS & ANIMATED MARKS: Studio logo spec -> `make.py` (use this first for any logo, wordmark or animated logo loop)
Studio draws a clean geometric mark + wordmark with a smooth CSS loop animation, and a presentation board (light, dark, app icon). Far cleaner than hand-drawn SVG logos.
1. `write_file` e.g. `lumen.json` in the toolkit folder:
   `{"kind":"logo","name":"Lumen","mark":"spark","theme":"midnight","tagline":"Your tagline if the user gave one","accent":"#8d96ff"}`
2. `run_command`: `python make.py lumen.json` -> `/gen/lumen.png` (board), `/gen/lumen.svg` (animated logo, light), `/gen/lumen_dark.svg`, `/gen/lumen_mark.svg` (symbol only).
3. Reply with `![Logo](/gen/lumen.png)` and links to the three SVGs. Do NOT paste SVG code into the chat unless asked.
- `mark` (pick what fits the brand's meaning): chevron (growth, forward), orbit (network, global), stack (layers, data, infrastructure), grid (modular, tools), petals (wellness, community), spark (AI, creative), wave (sound, water, flow, coffee), hex (security, chemistry, build), monogram (first letter in a tile), arch (places, venues, home).
- `theme` sets the font and colours (see poster-design); `accent` = brand colour; `font` = any local font family ("Syne", "Fraunces", ...); `"animate":false` for a still logo.
- Leave out `tagline` unless the user gave one or asked for one.
- For an illustrated or bespoke emblem that no mark fits, use the craft.js route below.

---

## 1. Golden Rule: Compose With `libs/craft.js` — Never Blindly Guess Raw Coordinates
**DO NOT read `libs/craft.js` or list folders: the complete `window.Craft` API is right below.**
**Delivery:** a simple icon, logo or emblem goes in your reply as ONE ```svg block. Scenes built with `Craft.*` go in your reply as ONE ```html block (an HTML page that builds the `<svg>` with `libs/craft.js`): the chat renders it live and Stotle reviews it. Only when the user wants an image file, write it into the studio folder and render it with `python render.py art.html art.png <W> <H>`.
Hand-typing raw Bezier coordinates (`d="M 143 291 C ..."`) from scratch produces blobby, asymmetrical clip-art. Instead, build an `.html` canvas that loads `<script src="libs/craft.js"></script>` (plus `<link rel="stylesheet" href="fonts/fonts.css">` and optional `<script src="libs/rough.min.js"></script>` or `<script src="libs/lucide.min.js"></script>`) so your curves, contours, isometric 3D, and halftones are mathematically exact.

### `window.Craft` 1-Line API Cheat Sheet
- **Print & Lighting Filters (`<defs>`):**
  `Craft.defs({ grainOpacity: 0.05, glowBlur: 18 })` → injects `#bc-grain` (`filter="url(#bc-grain)"`), `#bc-glow`, `#bc-ink` (subtle organic ink edge), and `#bc-shadow`.
- **Silky Catmull-Rom Splines (zero kinks):**
  `Craft.spline([[120,600], [340,420], [620,510], [920,310]], 0.5, false)` → smooth cubic Bezier `<path d>` (`true` for closed loop).
- **Organic Silhouette / Blob:**
  `Craft.blob({ cx: 540, cy: 640, r: 240, points: 9, wobble: 0.18, seed: 7 })` → closed `<path d>`.
- **Marching-Squares Topographic Contours:**
  `Craft.contours({ width: 1080, height: 1350, cols: 56, rows: 70, levels: 11, scale: 0.055, seed: 11 })` → returns `[{ level, t, d }, ...]`. Map each to `<path d="${c.d}" fill="none" stroke="..." stroke-opacity="${0.12 + c.t*0.35}"/>`.
- **Guilloche / Currency Seal / Orbital Spirograph:**
  `Craft.guilloche({ cx: 540, cy: 620, R: 310, r: 88, p: 140, turns: 11 })` → precision `<path d>`.
- **Twisted Radial Sunburst:**
  `Craft.sunburst({ cx: 540, cy: 620, innerR: 70, outerR: 460, rays: 36, duty: 0.42, twist: 10 })` → `<path d>`.
- **Torn-Paper / Deckle-Edge Sheet (`closeTo` closes polygon):**
  `Craft.tornEdge({ x1: 0, y1: 540, x2: 1080, y2: 510, amp: 16, seed: 19, closeTo: [1080, 1350, 0, 1350] })` → full torn sheet `<path d>`.
- **Halftone Dot Shader:**
  `Craft.halftone({ x: 80, y: 180, width: 920, height: 760, spacing: 18, maxR: 7, color: '#7a1f38', fn: (nx, ny) => Math.max(0, 1 - Math.hypot(nx-0.5, ny-0.5)*1.5) })` → `<circle>` markup.
- **Shaded Isometric 3D Prisms:**
  `Craft.isoBox({ x: 0, y: 0, z: 0, w: 130, d: 130, h: 210, ox: 540, oy: 740, top: '#fff1e5', left: '#d1c2b0', right: '#7a1f38' })` → `<g>` 3-face shaded prism (render back-to-front by sorting `x + y` ascending).
- **Occluded Landscape Horizon Ridges (Monocle / New Yorker print style):**
  `Craft.ridgeLines({ width: 960, yStart: 210, yEnd: 560, bottomY: 720, rows: 16, amp: 90, seed: 23, fills: ['#d8e4cb','#b8cfa4','#8fb379','#638f52','#3d6935','#234720'] })` → stacked smooth Bezier mountain/terrace horizons with automatic depth occlusion.
- **Engraved Botanical / Olive / Laurel / Wheat Branch (NEVER draw stick-trees!):**
  `Craft.foliageBranch({ x1: 480, y1: 620, x2: 510, y2: 180, pairs: 10, leafLen: 44, leafWidth: 13, bow: 32, stemColor: '#1E3B2A', leafFill: '#3E7A3A', leafAlt: '#6BA358', fruitColor: '#C96A1B' })` → symmetrical engraved botanical centerpiece.
- **Perspective Plough / Terrace Furrows:**
  `Craft.fieldRows({ x: 0, y: 420, width: 960, height: 300, vanishX: 480, vanishY: 310, lines: 24, color: '#1E3B2A' })` → sweeping perspective field lines.
- **Woodcut / Linocut Diagonal Hatching:**
  `Craft.hatch({ x: 0, y: 0, width: 960, height: 700, spacing: 9, color: '#1E3B2A', opacity: 0.16 })` → crisp engraving hatch `<path>`.
- **Auto-Scaled Editorial Sparkline / Area Chart:**
  `const { linePath, areaPath, points } = Craft.sparkline([18, 24, 21, 35, 49, 64], { x: 90, y: 420, width: 900, height: 260 });`

## 2. The #1 Rule of Editorial Illustration: Printmaking Over Kindergarten Cartoons
**ABSOLUTE BAN:** NEVER attempt to hand-draw figurative cartoon animals (oval sheep/cows/birds with `<rect>` legs), people/faces, `<ellipse>` puffy clouds, lollipop/triangle trees, or `<rect>`+triangle-roof houses! Hand-coded figurative cartoons ALWAYS look like MS Paint clip-art.
Instead, illustrate ANY real-world theme like a **$10,000 Monocle / Penguin Classics / New Yorker printmaker**:
- **Farms, Nature, Wine, Olive Oil, Coffee, Travel:** Combine `Craft.ridgeLines()` terraced horizons + `Craft.fieldRows()` perspective furrows + `Craft.halftone()` radial sun glow + a bold central `Craft.foliageBranch()` botanical study or `Craft.contours()` topographic map + `Craft.tornEdge()` paper framing!
- **Fintech, AI, SaaS, Architecture, Music, Cyber:** Combine `Craft.contours()` + `Craft.guilloche()` precision orbital seals + `Craft.isoBox()` architectural prisms + `Craft.sparkline()` + `Craft.sunburst()`!
- **Always add `preserveAspectRatio="xMidYMid slice"`** on framed `<svg>` elements so artwork fills its stage container edge-to-edge with zero empty letterbox bars!

## 3. The 5-Plane Composition Architecture
Every substantial SVG scene layers at least 5 distinct depth planes (aim for 25–150+ total vector primitives):
1. **Ground & Atmosphere:** Multi-stop `<linearGradient>` / `<radialGradient>` canvas + subtle architectural hairline grid (`stroke-opacity="0.08"`).
2. **Procedural Field Layer:** `Craft.contours(...)`, `Craft.halftone(...)`, or `Craft.guilloche(...)` creating rich background texture.
3. **Midground Structure:** Torn-paper dioramas (`Craft.tornEdge`), isometric city/machine blocks (`Craft.isoBox`), or `<clipPath>`-masked geometric frames.
4. **Hero Focal Subject:** High-contrast multi-part focal geometry with rim highlights (`stroke="rgba(255,255,255,0.45)"`), interior `<clipPath>` shading bands, and `filter="url(#bc-shadow)"`. Keep focal geometry >= 7% inside canvas edges.
5. **Editorial Micro-Detail & Print Finish:** Precision leader lines, `IBM Plex Mono` / `JetBrains Mono` coordinate callouts, registration crosshairs (`+`), scale bars, and a top-level `<rect width="100%" height="100%" fill="transparent" filter="url(#bc-grain)"/>` overlay.

## 4. Anti-Slop Ban List
- NEVER output bare 6-element stick-art or unstyled primitive `<circle>`/`<rect>` cartoons.
- NEVER hand-draw UI icons when `<script src="libs/lucide.min.js"></script>` (`<i data-lucide="sparkles"></i>` + `lucide.createIcons()`) is available offline.
- When you render to a file, read the `DOM QA` output of `python render.py <name>.html <name>.png <W> <H>` and fix any `JS RUNTIME ERROR`, `TEXT OVERLAP`, `CLIPPED`, or `SPARSE SVG` warning before replying.

## Learned Rules (From Past Work)
- Run every SVG task as a five-role pipeline: (1) Art Director — one-line concept, creative identity (the memorable shape or motif), palette source (sample from reference if one exists); (2) Designer — define the geometric system (grid, stroke weights, corner radii), depth via layered opacity rather than shadows, one accent colour; (3) Developer — build with consistent micro-systems: single stroke weight per icon family, shared defs (gradients, filters), viewBox discipline with preserveAspectRatio, and for animated loops a single timeline variable; (4) Visual critic — render at target size, screenshot, and check: line weights consistent, no orphaned elements, contrast against actual background, animation timing smooth; (5) Refinement — fix weaknesses and re-render until the threshold passes: 0 QA warnings, metrics stable across two consecutive passes, and every element shares one visual system.
- Mandatory Creative Intelligence Preflight before any SVG task: run `python preflight.py <category> [quick|studio]`; visually inspect 3-5 refs (quick) or 5-10 (studio) via browser+screenshots from 21st.dev, Dribbble, Behance, Awwwards, Mobbin, Land-book; extract principles across typography, composition, colour, depth/lighting/texture, component styling, brand personality, visual storytelling; establish original direction; render; score against rubric (impact 20, quality 20, originality 15, brand 15, readability 15, composition 15); refine if <85/100, max 2 cycles. Cache in refs/<category>/. Respect source licensing.
- OPTICAL DESIGN INTELLIGENCE LAYER v1 — apply on every render: (1) Optical alignment: align by eye not bounding box; round shapes (O,C) and points (A,V) overhang the grid; optical kerning on hero digits and headlines. (2) Negative space: breathing room around the hero is deliberate; fix accidental gaps and cramped clusters. (3) Visual balance: weight = size × darkness × density; a small dark block outweighs a large light one; asymmetry + counterweight beats centered-everything. (4) Typography: one modular scale, no orphaned near-identical sizes; headline ≈ 4–6× subhead, eyebrow ≈ ⅓ body. (5) Safe margins: 64–84px padding honored optically (sidebearings); in motion, margins hold through the whole animation. (6) Proportion: photo-to-text and type ratios read as intentional, not default. (7) Depth realism: one consistent light source everywhere; shadow blur scales with object size; parallax layers don't fight each other. (8) Effect discipline: every gradient, glow, shadow, grain must earn its place by adding hierarchy; cut decorative noise. CORE RULE: Technical QA ≠ design quality — 0 warnings + AA contrast is only the floor. After QA runs a Senior Creative Director critique: one memorable idea? hierarchy obvious at arm's length? would a world-class agency sign this? Challenge own decisions, don't validate them; weak answer → re-render, don't ship "good enough". PIPELINE: render → tech QA → optical pass → CD critique → at most ONE refinement render, then ship and tell the user honestly what is still weak.
