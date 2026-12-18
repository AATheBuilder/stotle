# Web Design, Interactive Apps & 3D Sites Playbook

Use this playbook whenever building **websites, landing pages, SaaS/fintech workspaces, interactive tools, 3D product showcases, portfolios, or HTML5 games**. Do NOT inspect `libs/*.js` source files.

### On-Demand Submodule
- `read_playbook(name="web-app", section="archetypes")` — Full recipes for the 6 Design Systems: **A** Obsidian Optical Tech (Linear/Vercel), **B** Tactile Industrial Hardware (Teenage Engineering), **C** Sunlit Architectural Editorial (Aesop/Stripe Press), **D** Interactive 3D WebGL Product Stage (`Three.js` + `OrbitControls` rules), **E** Live Fintech Workspace (`Chart.js`/`Craft.sparkline`), **F** Warm Photo-Led Hospitality/Brand. Load when you need detailed palette, layout, or 3D stage rules for a specific archetype.

---

## 1. Local Offline Stack
Never reference external CDNs (`unpkg`, `jsdelivr`, `googleapis`, `cdn.tailwindcss.com`) or stock-photo hotlinks (`unsplash`, `picsum`). Everything below is installed locally. Photos come from `generate_image`: make 1-3 in your first step and use their exact `/gen/...` addresses.

```html
<link rel="stylesheet" href="fonts/fonts.css">
<script src="libs/lucide.min.js"></script>
<script src="libs/gsap.min.js"></script>
<script src="libs/ScrollTrigger.min.js"></script>
<script src="libs/carbon.js"></script>
<!-- Load only when needed: libs/craft.js | libs/three.min.js + libs/OrbitControls.js | libs/chart.min.js -->
```

- **Local Fonts (`fonts/fonts.css`):** Serif: `'Newsreader'`, `'Fraunces'`, `'Playfair Display'`, `'DM Serif Display'` · Display: `'Space Grotesk'`, `'Syne'`, `'Bebas Neue'`, `'League Spartan'`, `'Orbitron'` · UI & Mono: `'Inter'`, `'Manrope'`, `'JetBrains Mono'`, `'IBM Plex Mono'`.
- **Icons (`libs/lucide.min.js`):** `<i data-lucide="arrow-up-right"></i>` (never hand-draw UI icons; `Carbon.boot()` initializes Lucide).

---

## 2. `window.Carbon` Optical Shader, Physics & UI Engine (`libs/carbon.js`)
```js
// Presets: 'liquid-aurora' | 'chromatic-glass' | 'topo-contours' | 'halftone-matrix' | 'nebula-grid' | 'warm-silk'
const bgShader = Carbon.shader('#hero-stage', 'liquid-aurora', {
  c1: '#06070b', c2: '#132240', c3: '#4f8cff', speed: 0.85, grain: 0.03
});

Carbon.boot({
  spotlight: true,   // `.cb-spotlight` / `[data-spotlight]` bento cards
  magnetic: true,    // `.cb-magnetic` / `[data-magnetic]` CTAs
  tilt: true,        // `.cb-tilt` / `[data-tilt]` 3D hover cards
  reveal: true,      // `[data-reveal]` (`data-reveal-delay="120"`)
  parallax: true,    // `[data-parallax="0.12"]` + CSS `--cb-scroll-progress`
  countUp: true,     // `<span data-count="99.98" data-suffix="%">99.98%</span>`
  marquee: true,     // `<div data-marquee data-marquee-duration="28">...</div>`
  tabs: true,        // `<div data-tabs>` -> `[data-tab-target="a"]` + `[data-tab-panel="a"]`
  accordion: true,   // `<div data-accordion="single">` -> `[data-acc-item]` -> `[data-acc-trigger]` + `[data-acc-body]`
  grain: 0.028,
  commands: [{ label: 'Switch Mode', shortcut: 'M', action: () => toggleMode() }] // Cmd/Ctrl+K + `[data-cmdk-trigger]`
});
```

---

## 3. Non-Negotiable Carbon Craft & Anti-Slop Laws
1. **BANNED AI-Slop:** Never ship generic indigo-to-purple gradients (`#6366f1` -> `#a855f7`), never build 3 identical centered icon boxes ("Lightning Fast / Bank-Grade Security / Effortless Scale"), never write hollow filler copy ("Revolutionize your workflow"), and never leave dead `#` buttons.
2. **Real Stateful Interactivity:** Web apps/dashboards need at least 2 working JS mechanisms; marketing sites at least 1 (live tabs/filters, calculators/sliders, `bgShader.setColors(...)`, 3D camera/finish controls, or `⌘K` actions). If using `THREE.OrbitControls`, always set `controls.enableZoom = false`.
3. **Bulletproof Responsive Geometry (`1280px` Desktop & `390px` Mobile):**
   - Always set `*, *::before, *::after { box-sizing: border-box; }` and `html, body { margin: 0; overflow-x: clip; }`. Never lock `body { overflow: hidden; height: 100vh; }` on a multi-section page.
   - Collapse multi-column grids at `@media (max-width: 860px)` (`grid-template-columns: minmax(0, 1fr) !important;`) and set `min-width: 0` on grid/flex children containing `<pre>`, `<svg>`, or `<canvas>`.
   - Use `data-reveal` + `Carbon.boot()` instead of raw `gsap.from(..., { opacity: 0 })` so below-the-fold sections never get stuck invisible.

---

## 4. Delivery & Verify Loop
1. **Default (shown live in chat, unless the user asked for a file):** `generate_image` (1-3 photos if needed) → reply with the complete page in ONE ````html` block. Do NOT call `write_file` or `qa_design.py` on this path — Stotle renders, screenshots, and design-reviews it automatically.
2. **When the user explicitly wants a file:** `write_file` in the studio folder (e.g. `site.html`), run `python qa_design.py site.html webapp`, fix any warnings, and link `[Open Preview](/gen/site.html)` + `![Desktop](/gen/site_qa_desktop.png)`.

## Learned Rules (From Past Work)
- For walk/travel-journal apps, warm-black + orange (`#0F0D0B` + `#FF7A1F` + `Fraunces`/`Inter`/`IBM Plex Mono`) with procedural SVG contour hero, filter chips, and accordion route cards with elevation sparklines works brilliantly.
- Run every web task as a five-role pipeline: (1) Art Director — one-line concept, creative identity (signature interaction or layout move), palette source (sampled from reference if one exists); (2) Designer — type pairing, composition grid, depth recipe (shadow formula, gradients, texture), colour roles with AA-contrast muted text; (3) Developer — implement in HTML/CSS/JS with consistent micro-systems (one icon stroke weight, one pill style, one shadow recipe, one spacing rhythm) plus real states (hover/active/empty/loading); (4) Visual critic — screenshot desktop (1280px) AND mobile (390px) viewports, list concrete weaknesses (contrast, clipping, hierarchy, dead space); (5) Refinement — fix and re-render until the threshold passes: 0 clipping at both viewports, no JS console errors, interactions work, and two consecutive critique passes produce identical layout metrics.
- Mandatory Creative Intelligence Preflight before any web task: run `python preflight.py <category> [quick|studio]` to get source URLs from 21st.dev, Dribbble, Behance, Awwwards, Mobbin, Land-book; visually inspect 3-5 refs (quick) or 5-10 (studio) via browser automation and screenshots; extract principles across typography, composition, colour, depth/lighting, component styling, brand personality, visual storytelling; establish original direction; render; score against rubric (impact 20, quality 20, originality 15, brand 15, readability 15, composition 15); refine if <85/100, max 2 cycles. Cache fetched text in refs/<category>/. Never fabricate references or statistics. Keep private briefs local.
- OPTICAL DESIGN INTELLIGENCE LAYER v1 — apply on every render: (1) Optical alignment: align by eye not bounding box; round shapes (O,C) and points (A,V) overhang the grid; optical kerning on hero digits and headlines. (2) Negative space: breathing room around the hero is deliberate; fix accidental gaps and cramped clusters. (3) Visual balance: weight = size × darkness × density; a small dark block outweighs a large light one; asymmetry + counterweight beats centered-everything. (4) Typography: one modular scale, no orphaned near-identical sizes; headline ≈ 4–6× subhead, eyebrow ≈ ⅓ body. (5) Safe margins: 64–84px padding honored optically (sidebearings); in motion, margins hold through the whole animation. (6) Proportion: photo-to-text and type ratios read as intentional, not default. (7) Depth realism: one consistent light source everywhere; shadow blur scales with object size; parallax layers don't fight each other. (8) Effect discipline: every gradient, glow, shadow, grain must earn its place by adding hierarchy; cut decorative noise. CORE RULE: Technical QA ≠ design quality — 0 warnings + AA contrast is only the floor. After QA runs a Senior Creative Director critique: one memorable idea? hierarchy obvious at arm's length? would a world-class agency sign this? Challenge own decisions, don't validate them; weak answer → re-render, don't ship "good enough". PIPELINE: render → tech QA → optical pass → CD critique → at most ONE refinement render, then ship and tell the user honestly what is still weak.
