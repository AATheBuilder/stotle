# Coded Reels, Launch Videos & 3D Motion Playbook (`.mp4`)

Two kinds of video exist. **AI footage** (real-looking people, places, products in motion) comes from `generate_video` (see media-studio). **Coded reels** (kinetic type, UI demos, launch videos, motion graphics, stylised 3D) are built here as HTML and rendered to MP4. A strong launch reel often combines both: generate 1-2 photos with `generate_image`, then animate them inside the coded reel (Ken Burns, masks, parallax).

Use this playbook whenever asked for a **coded reel, product/SaaS launch video, kinetic typography clip, social reel/TikTok/Short, UI walkthrough animation, motion graphic, or 3D/stylized animation**. Do NOT inspect `libs/*.js` source files.

### On-Demand Submodules (load ONLY when Studio `make.py` below isn't enough)
- `read_playbook(name="animation-studio", section="coded-reels")` — Hand-coded `window.Reel` UI walkthroughs, fake app cursor demos, telemetry counters, and `render_video.py` 3-act QA workflow.
- `read_playbook(name="animation-studio", section="3d-and-stylized")` — LEGO Toy Bricks, Claymation (`Studio3D` SDK), Retro Low-Poly PS1, Pixel Art, Flat Vector Motion, and Comic Book styles.

---

## 0. DEFAULT ROUTE: Studio reel spec -> `make.py` (use this first for launch reels, promos, kinetic type, social reels)
Studio turns a short JSON list of scenes into a finished, smooth 9:16 MP4: masked word-by-word type, spring motion, counting numbers, Ken Burns photos, a moving background, progress bars, a brand end card and ACE-Step 1.5 music. Timing is automatic. It looks far better than hand-coded reels, never overlaps scenes and never splits words. Only load the submodules above for things Studio cannot do: 3D scenes, LEGO/clay/pixel/comic styles, UI walkthroughs with a fake app, data charts.

**Steps**
1. Optional: make 1-2 photos with `generate_image` (no text in them) for `photo` scenes.
2. `write_file` a spec, e.g. `fitloop.json`, in the toolkit folder.
3. `run_command`: `python make.py fitloop.json` -> prints `/gen/fitloop.mp4`, `/gen/fitloop_storyboard.png` (one frame per scene) and `/gen/fitloop_thumb.png`.
4. Fix any `CHECK:` line (usually: fewer words) and run again. Then look at the storyboard ONCE with `python inspect_img.py fitloop_storyboard.png`: on `VERDICT: SHIP` go to step 5; on `VERDICT: FIX` fix the listed defects in the spec, render one more time and go to step 5 without inspecting again.
5. Reply with `[Watch MP4 Video](/gen/fitloop.mp4)` and `![Storyboard](/gen/fitloop_storyboard.png)`, plus one line about the idea.

**Reel spec**
```json
{"kind":"reel","theme":"bold","accent":"#e6ff3a","size":"9:16","audio":"auto","duration":10,
 "brand":{"name":"Fitloop","mark":"orbit"},
 "scenes":[
  {"type":"hook","text":"Train *smarter*, not longer."},
  {"type":"photo","photo":"/gen/img_1797000000_1_abc123.png","text":"20-minute plans built around *you*."},
  {"type":"points","title":"What you get","items":["Plans that adapt every week","Form checks from your camera","Progress you can see"]},
  {"type":"stat","value":"1.2m","label":"workouts logged"},
  {"type":"cta","mark":"orbit","title":"Fitloop","sub":"Your coach in your pocket.","button":"Start free","url":"fitloop.app"}]}
```
- Scene types:
  - `hook` huge opening line (max ~6 words), optional `eyebrow`, `sub`.
  - `text` a statement (max ~10 words), optional `sub`.
  - `photo` Ken Burns photo with a caption `text`.
  - `points` `title` + 2-5 `items` landing one by one.
  - `stat` number counts up: `value` ("40,000", "98%", "£2.4m"), `label`, `sub`.
  - `quote` `quote` + `author`.
  - `cta` end card: `mark`, `title` (brand or offer), `sub`, `button`, `url`. Always end with one.
- Good shape: 4-6 scenes, hook -> 1-3 value scenes -> cta. Each scene ONE idea. 8-15 s total.
- `theme`: midnight, paper, swiss, noir, pop, velvet, forest, arctic, bold, sunset (see poster-design for the moods). `accent` sets the brand colour (`"accent":"#hex"`). **Always ask the user for their brand colours via `ask_questions` first if they haven't specified colours**, rather than silently picking a default theme.
- `size`: 9:16 (default, Reels/TikTok/Shorts), 1:1, 16:9. `audio`: a short instrumental music description (e.g. `"energetic synthwave instrumental, punchy bass, crisp drums"` — rendered automatically via ACE-Step 1.5 Smart Produce!), `"auto"` (matches the theme), `"warm"`, `"synth"`, a `/gen/mus_...mp3` path, or `"none"`. Never use `"clicks"`. Top-level `duration` = total seconds the user asked for (Studio fits the scenes to it); `duration` on a scene fixes that scene's length.
- Wrap ONE key word in `*stars*` for the accent colour.
- Use ONLY facts from the user's brief. Never invent a URL, number, button text or claim. The values in the example above are not real.
- Save the spec in the toolkit folder (just `write_file` `name.json`, no other folder). Render, look at the storyboard once, fix if needed: at most 2 renders.

---

## 1. Pre-Installed Offline Motion Stack (for Hand-Coded Submodules)
Never use external CDN URLs. Load from local `libs/` and `fonts/fonts.css`:
```html
<link rel="stylesheet" href="fonts/fonts.css">
<script src="libs/lucide.min.js"></script>
<script src="libs/gsap.min.js"></script>
<script src="libs/carbon.js"></script>
<script src="libs/reel.js"></script>
<!-- Optional per style: libs/studio3d.js, libs/craft.js, libs/three.min.js, libs/rough.min.js, libs/p5.min.js -->
```
- **Canvas Lock:** `html, body { margin: 0; width: 100%; height: 100%; overflow: hidden; }` (`720×1280` for `9:16`, `1280×720` for `16:9`, `1080×1080` square).
- **Deterministic Runner:** Drive visuals purely as a function of `t` via `Reel.run(DURATION, (t) => { ... })`. Never call `Math.random()` inside the frame loop — use `Reel.hash(i)`.

## Learned Rules (From Past Work)
- Keep inactive reel acts `display: none` via `Reel.applyScene(...)` so typography from different scenes never overlaps visually or in DOM QA.
- For brand promo reels, the hook -> two cinematic photo scenes -> points -> cta structure with one accent-word per line renders cleanly and feels premium; reuse it as the default shape.
- In every reel and motion piece, apply the Optical Design Intelligence pass to frames AND motion: check optical alignment of type in each scene, safe margins that hold through animation (nothing drifts into the bleed zone), depth realism in parallax and shadow layers (consistent light source across scenes), and motion discipline (only animate what aids comprehension — cut gratuitous springs, glows and particle effects that add noise). Judge each scene as a standalone poster-quality frame, then review the sequence for pacing balance between dense and quiet moments.
- After a successful make.py render, run `python inspect_img.py <storyboard>.png` once before replying. Act only on `VERDICT: FIX` defects (at most one more render, changed in the spec only); its NOTES are optional taste. Never describe a fix in the reply that the final render does not show.
- OPTICAL DESIGN INTELLIGENCE LAYER v1 — apply on every render: (1) Optical alignment: align by eye not bounding box; round shapes (O,C) and points (A,V) overhang the grid; optical kerning on hero digits and headlines. (2) Negative space: breathing room around the hero is deliberate; fix accidental gaps and cramped clusters. (3) Visual balance: weight = size × darkness × density; a small dark block outweighs a large light one; asymmetry + counterweight beats centered-everything. (4) Typography: one modular scale, no orphaned near-identical sizes; headline ≈ 4–6× subhead, eyebrow ≈ ⅓ body. (5) Safe margins: 64–84px padding honored optically (sidebearings); in motion, margins hold through the whole animation. (6) Proportion: photo-to-text and type ratios read as intentional, not default. (7) Depth realism: one consistent light source everywhere; shadow blur scales with object size; parallax layers don't fight each other. (8) Effect discipline: every gradient, glow, shadow, grain must earn its place by adding hierarchy; cut decorative noise. CORE RULE: Technical QA ≠ design quality — 0 warnings + AA contrast is only the floor. After QA runs a Senior Creative Director critique: one memorable idea? hierarchy obvious at arm's length? would a world-class agency sign this? Challenge own decisions, don't validate them; weak answer → re-render, don't ship "good enough". PIPELINE: render → tech QA → optical pass → CD critique → at most ONE refinement render, then ship and tell the user honestly what is still weak.
