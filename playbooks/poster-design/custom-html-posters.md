# Poster Design Submodule: Custom Hand-Coded HTML/Shader/Printmaking Posters

Load this submodule ONLY when the brief needs bespoke WebGL optical shaders (`Carbon.shader`), 3D `Three.js` sculptures, or editorial vector printmaking (`Craft.*`) that Studio `make.py` JSON specs cannot express.

---

## 1. Pre-Installed Offline Fonts, Shaders, 3D & Printmaking Stack
Always use local `fonts/fonts.css` and `libs/*.js` (never external CDNs):

```html
<link rel="stylesheet" href="fonts/fonts.css">
<script src="libs/lucide.min.js"></script>
<script src="libs/craft.js"></script>
<script src="libs/carbon.js"></script>
<!-- Optional 3D centerpiece: <script src="libs/three.min.js"></script> -->
```

- **Fonts:** `'Newsreader'`, `'Fraunces'`, `'Playfair Display'`, `'DM Serif Display'`, `'Space Grotesk'`, `'Syne'`, `'Bebas Neue'`, `'League Spartan'`, `'Orbitron'`, `'Manrope'`, `'Inter'`, `'IBM Plex Mono'`, `'JetBrains Mono'`.
- **AI Photography (`generate_image`):** for real-world subjects (food, coffee, products, places, people, fashion, events) a bespoke photo is usually the strongest centerpiece. Make it FIRST with krea-2-turbo at the poster's shape (832x1216 for 4:5 / 9:16, 1024x1024 square, 1344x768 wide), art-directed with light, lens, colour grade matching the palette, and "no text, no logos". Use its address WITHOUT the leading slash (`gen/img_....png`, the studio folder links to the pictures) as a full-bleed `background-image` or a framed `<img>`, with a gradient scrim behind type. Put the headline and brand in HTML type, never inside the photo.
- **Two Code Visual Engines (WebGL works in `render.py` & `render_carousel.py`):**
  1. **Optical Shader & 3D Tech/Brand Cards (`libs/carbon.js` + optional `libs/three.min.js`):**
     - Call `Carbon.shader('#bg', 'liquid-aurora' | 'chromatic-glass' | 'topo-contours' | 'halftone-matrix' | 'nebula-grid' | 'warm-silk', { c1, c2, c3, grain: 0.035 })` for instant Stripe / Linear / Apple-grade optical backdrops, layered beneath smoked glass UI cards, `Craft.sparkline()` telemetry, or a `THREE.MeshPhysicalMaterial` 3D glass/chrome sculpture!
  2. **Editorial Vector Printmaking (`libs/craft.js` — MANDATORY on illustrated posters!):**
     - `Craft.defs({ grainOpacity: 0.05 })` (`#bc-grain`, `#bc-glow`, `#bc-shadow`), `Craft.ridgeLines(...)`, `Craft.foliageBranch(...)`, `Craft.fieldRows(...)`, `Craft.contours(...)`, `Craft.guilloche(...)`, `Craft.sunburst(...)`, `Craft.tornEdge(...)`, `Craft.halftone(...)`, `Craft.isoBox(...)`, `Craft.hatch(...)`.

---

## 2. Single Social Posts & Editorial Posters (`1080×1350`, `1080×1080`, `1200×630`)
- **Fixed Artboard:** `html, body { margin: 0; padding: 0; width: <W>px; height: <H>px; overflow: hidden; }` with `64px–84px` safe outer margins and intentional CSS Grid zones (`masthead` / `hero-visual` / `metric-or-copy` / `colophon`) so text NEVER collides with edges or focal art.
- **SVG Fit Rule:** Always set `preserveAspectRatio="xMidYMid slice"` on framed `<svg>` stages so artwork fills 100% edge-to-edge without letterbox gaps.
- **STRICT ANTI-CLIP-ART LAW:** NEVER hand-draw `<ellipse>`/`<rect>` cartoon animals, boxes, cups, clouds, stick-trees, faces, or triangle-roof houses! Represent real-world subjects with a **generated photo** (`generate_image`), and tech subjects via **optical WebGL shaders (`Carbon.shader`)**, **3D physical materials (`Three.js`)**, **precision UI/telemetry bento cards**, or **Monocle/Pentagram printmaking (`Craft.*`)**.

### Five Signature Art Directions
0. **Photo-Led Editorial (*Kinfolk / Aesop / Apple product launch*):** full-bleed generated photo (krea-2-turbo), a dark gradient scrim on the text side, oversized serif or tight grotesk headline (80–120px), a small mono eyebrow pill (`NEW · MONTHLY SUBSCRIPTION`), one CTA pill, and a hairline colophon row. Best default for food, drink, fashion, hospitality, consumer products.
1. **Carbon Optical Launch Card (*Linear / Vercel / Raycast*):** `#06070B` + `Carbon.shader(..., 'liquid-aurora' | 'chromatic-glass')` + smoked-glass UI centerpiece (`backdrop-filter: blur(24px)`, `1px` specular border) + `'Space Grotesk'` (`-0.035em`) + `'JetBrains Mono'` version/metric pills.
2. **Tactile Hardware / Swiss Brutalist (*Teenage Engineering / Pentagram*):** `#F2F0EA` or `#121211` + `#FF4D00` vermilion + exposed `1.5px` grid rules + `+` registration crosshairs + oversized tabular numerals + `Carbon.shader(..., 'halftone-matrix')` or `Craft.isoBox()`.
3. **Broadsheet Editorial (*FT / Monocle / Stripe Press*):** Salmon `#FFF1E5` or Alabaster `#F6F2EA` + Espresso `#181411` + Claret `#7F2B45` (`'Newsreader'` / `'Fraunces'` display + `'IBM Plex Mono'` colophon + `Craft.*` 5-plane printmaking).
4. **Midnight Outrun / Cyber Chrome:** `#070412` + `Carbon.shader(..., 'nebula-grid')` + `'Orbitron'` / `'Syne'` metallic gradient headline + cyan/magenta rim lighting.

---

## 3. Single-Post Render & QA Loop
1. Write `post.html` via `write_file`.
2. Render & run automatic DOM/overlap/clipping QA:
   `python render.py post.html post.png 1080 1350`
   - Fix any `DOM QA` warning before replying.
3. Look at the result critically (`python inspect_img.py post.png` gives a second opinion): text inside its frame? hierarchy clear at thumbnail size? Apply at most 1 surgical `edit_file` + re-render if needed.
4. Display both inline:
   `![Design](/gen/post.png)`
   `[Open Preview](/gen/post.html)`
