# Web App Submodule: Six Signature Design Systems (Detailed Archetype Blueprints)

Pick ONE coherent design system that fits the user's domain (and adapt its accent/background to any brand colours the user chose):

---

### Archetype A — Obsidian Optical Tech (*Linear / Raycast / Vercel*)
- **Palette:** Canvas `#06070B`, Elevated Card `rgba(255,255,255,0.032)`, Hairline `rgba(255,255,255,0.08)`, Text `#F5F7FA` / `#8A93A6`, Optical Accent `#5E9EFF` or `#38BDF8` or `#10B981`.
- **Signature Craft:** Full-bleed `Carbon.shader('#hero', 'liquid-aurora' | 'chromatic-glass')` masked softly into `#06070B` at bottom; floating smoked-glass pill navbar with `⌘K` button (`data-cmdk-trigger`); asymmetric 12-column bento grid (`grid-template-columns: repeat(12, 1fr)` with `7 + 5` and `4 + 4 + 4` spans) where every card has `data-spotlight` + live mini UI widgets inside cards (interactive code/config switcher, live latency graph via `Craft.sparkline`, keyboard shortcut matrix).
- **Type Triad:** `'Space Grotesk'` (`-0.035em` display) + `'Inter'` (body) + `'JetBrains Mono'` (`tabular-nums` badges/metrics).

### Archetype B — Tactile Industrial Hardware (*Teenage Engineering / Braun / Nothing*)
- **Palette:** Matte Anodised Aluminum `#EAE6DF` (ink `#141413`) OR Matte Graphite `#121211` (ink `#F2EFE9`) + Safety International Orange `#FF4D00` + LED Lime/Amber `#EAB308`.
- **Signature Craft:** Exposed `1px` technical grid lines, corner registration crosshairs (`+`), monospace spec indices (`SYS.04 // REV-B`), `Carbon.shader('#hero', 'halftone-matrix')`, physical bevel push-buttons (`box-shadow: 0 3px 0 #000` with `:active { transform: translateY(2px); box-shadow: 0 1px 0 #000 }`), and tactile interactive sliders, frequency/mode toggles, or rotary/stepped controls that update live readouts or WebAudio synthesis.
- **Type Triad:** `'Space Grotesk'` + `'IBM Plex Mono'` (`uppercase`, `letter-spacing: 0.06em` labels).

### Archetype C — Sunlit Architectural Editorial (*Aesop / Aman / Stripe Press / Luxury Studio*)
- **Palette:** Warm Alabaster `#F6F2EA`, Surface `#EFE8DA`, Rule `rgba(24,20,17,0.12)`, Espresso Ink `#181411`, Muted `#6A6056`, Terracotta/Claret `#8C2D19`.
- **Signature Craft:** `Carbon.shader('#hero', 'warm-silk')` or `Craft.contours()` subtle linework; oversized literary serif hero (`'Newsreader'` or `'Fraunces'`, `font-size: clamp(2.8rem, 6.4vw, 5.6rem)`, `line-height: 0.96`, `letter-spacing: -0.03em` with italic emphasis words); sticky split-scroll chapters (`position: sticky; top: 5.5rem` left index + scrolling editorial dossier/interactive estimator right); generous negative space.
- **Type Triad:** `'Newsreader'` / `'Fraunces'` + `'Manrope'` + `'IBM Plex Mono'` (`01 — 04` chapter markers).

### Archetype D — Interactive 3D WebGL Product Stage (*Apple Studio / Lusion*)
- **Signature Craft:** Hero `<canvas id="stage3d">` powered by `THREE.WebGLRenderer({ antialias: true, alpha: true })`, `renderer.toneMapping = THREE.ACESFilmicToneMapping`, `THREE.MeshPhysicalMaterial({ color, metalness: 0.75, roughness: 0.18, clearcoat: 1.0 })`, 3-point studio `DirectionalLight` + rim light, and smooth procedural geometry assembly (multi-part precision hardware, watch/audio chassis, architectural pavilion, or orbital sculpture).
- **MANDATORY 3D Rules:**
  1. Always set `controls.enableZoom = false` on `THREE.OrbitControls` so scrolling the webpage is NEVER hijacked by canvas zoom!
  2. Provide interactive **Finish / Colorway Swatches** + **Camera Angle Presets** (`Overview`, `Macro Optics`, `Exploded View`) that smoothly tween materials/positions via `gsap.to(camera.position, { x, y, z, duration: 1.1, ease: 'power3.inOut' })`!

### Archetype E — High-Density Live Workspace / Fintech Terminal (*Mercury / Ramp / Fey*)
- **Signature Craft:** Sub-millisecond feel workspace with live KPI strip (`font-variant-numeric: tabular-nums`), interactive timeframe pills (`24H / 7D / 30D / 1Y`) that dynamically recompute metrics + smoothly update `Chart.js` or `Craft.sparkline()`, live search/category filter over rich rows, interactive ROI/pricing slider calculator, and a clickable detail drawer/modal.

### Archetype F — Warm Photo-Led Brand (*Aesop / Kinfolk / Aman / specialty food & hospitality*)
- **When:** restaurants, coffee, hotels, fashion, interiors, wellness, craft products: anything people buy with their senses.
- **Palette:** taken from the generated photos (sample the dominant dark and the warm accent), e.g. Ink `#15110E`, Bone `#F3EDE4`, Ember `#C8673A`.
- **Signature Craft:** full-bleed generated hero photo (1344x768, krea-2-turbo) with a bottom gradient scrim and a slow Ken Burns or scroll-zoom; oversized serif headline (`'Fraunces'` or `'Newsreader'`, italic emphasis word in the accent); a split section pairing a tall 832x1216 photo with numbered process steps; product/menu cards with hover zoom; a `data-marquee` ticker of brand values; one working interaction (menu or product tabs, a subscription toggle, a booking/date picker mock that updates a summary).
- **Type Triad:** `'Fraunces'` / `'Newsreader'` + `'Inter'` / `'Manrope'` + `'IBM Plex Mono'` (labels, prices).
