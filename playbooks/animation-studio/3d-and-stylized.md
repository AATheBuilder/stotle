# Animation Studio Submodule: 3D & Stylized Scene Recipes (`Three.js` / `Studio3D` / `Canvas` / `SVG`)

Load this submodule ONLY when building stylized 3D, stop-motion claymation, LEGO bricks, retro PS1 low-poly, pixel art, Kurzgesagt vector motion, or comic-book reels. Afterwards, render with `render_video.py` (see `coded-reels` section if needed).

---

### Style A — Toy Bricks (LEGO Studio 3D)
- **Materials:** Glossy ABS plastic via `new THREE.MeshPhysicalMaterial({ color, roughness: 0.16, metalness: 0.02, clearcoat: 1.0, clearcoatRoughness: 0.08 })`.
- **Geometry:** `1 stud = 0.8` units, `1 brick H = 0.96` (`1 plate = 0.32`), shrink width/depth by `0.02` seam gap + top `CylinderGeometry(0.24, 0.24, 0.17, 20)` studs.
- **Minifig Rig:** Hierarchical `THREE.Group` pivots at hips & shoulders (`Math.sin(t * 7) * 0.65` walk swing + 2×-freq vertical bob), yellow cylindrical neck post + head (`CylinderGeometry(0.36, 0.36, 0.62, 24)`) with `THREE.CanvasTexture` face + `ACESFilmicToneMapping`.

### Style B — Claymation (12fps Tactile Stop-Motion 3D — ALWAYS Load `libs/studio3d.js`!)
- **MANDATORY SDK (`<script src="libs/three.min.js"></script><script src="libs/studio3d.js"></script>`):**
  NEVER hand-code raw `CylinderGeometry` arms or detached floating hand spheres! Use `window.Studio3D`:
  - `const { renderer, scene, camera, lights } = Studio3D.createStage('#stage', { width: 720, height: 1280, fov: 46, background: 0x141020 });`
  - **9:16 Safe Camera Distance:** Vertical `9:16` has a narrow horizontal FOV (`~27°` at `fov: 46` — NEVER use `fov < 42`!). Keep all characters and background props within `x ∈ [-1.6, +1.6]` and verify camera Z with `Studio3D.computeSafeDistance(camera, spanX, spanY)` so heads/shoulders never crop off the left/right edges!
  - **Hierarchical Jointed Clay Characters (zero floating hands):**
    `const dad = Studio3D.createClayPerson({ role: 'adult', coatColor: 0x296344, scarfColor: 0xc93b32, beard: true });`
    `const kid = Studio3D.createClayPerson({ role: 'child', coatColor: 0xc83745, scarfColor: 0xf5c242, hat: 'beanie' });`
    Animate joints cleanly via `.waist.rotation`, `.head.rotation`, `.leftArm.shoulder.rotation`, `.leftArm.elbow.rotation`, `.rightArm.shoulder.rotation`, `.setSquash(sq)`, and `.walk(tc)`. Note Euler sign: positive `leftArm.shoulder.rotation.z` swings left arm INWARD; negative swings OUTWARD/UP (`rightArm.shoulder.rotation.z` is opposite: positive = OUTWARD/UP, negative = INWARD). `shoulder.rotation.x < 0` raises arm FORWARD!
  - **Sculpted Clay Props & Geometry:** `Studio3D.clayMaterial(hex)`, `Studio3D.roundedBoxGeo(w, h, d, r)`, `Studio3D.taperedCapsuleGeo(rTop, rBot, len)`, `Studio3D.createToyTrainSet({ radius })` (call `trainSet.update(tc)`), `Studio3D.createGiftBox(...)`, `Studio3D.createTeddyBear(...)`, `Studio3D.createPineTree(...)`.
  - **12fps Snap:** Quantize character motion inside `Reel.run`: `const tc = Math.floor(t * 12) / 12;`.

### Style C — Retro Low-Poly (PS1 / N64 1997)
- Render `Three.js` at `240×426` (`renderer.setSize(240, 426, false)`) stretched via CSS `image-rendering: pixelated;`, `flatShading: true`, `THREE.Fog`, low-segment meshes.

### Style D — Pixel Art (Crisp Integer Canvas)
- Draw onto `<canvas width="180" height="320">` with `ctx.imageSmoothingEnabled = false`, integer `Math.round()`, 16-color palette, 3-layer parallax.

### Style E — Flat Vector Motion (Kurzgesagt / Editorial SVG)
- Full-bleed SVG (`viewBox="0 0 720 1280"`, `preserveAspectRatio="xMidYMid slice"`) + `libs/craft.js` splines/halftones scrubbed smoothly via `Reel.interpolate` & `Reel.spring`.

### Style F — Comic Book (Spider-Verse Halftone & Ink)
- Inverted-hull black outlines (`BackSide` scaled `1.035`), stepped `12fps` subject motion over smooth `30fps` camera pan, halftone dots + tilted `'Syne'`/`'Orbitron'` action FX.
