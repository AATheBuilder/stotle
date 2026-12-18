# Animation Studio Submodule: Hand-Coded `window.Reel` Launch Reels & 3-Act QA

Load this submodule ONLY when hand-coding custom UI walkthroughs, fake app demos, cursor-click telemetry reels, or custom motion graphics that Studio `make.py` JSON specs cannot express.

---

## 1. Remotion-Grade Coded Launch Reels & Kinetic Motion (`window.Reel` — `libs/reel.js`)
Use `window.Reel` to build **Apple / Stripe / Linear / Remotion–tier** coded reels with spring physics, clean multi-act cuts, masked kinetic typography, 3D floating UI cards, and choreographed cursor clicks:

```js
// 1. Optional live WebGL shader backdrop (auto-synced to `t` during MP4 export!)
const bg = Carbon.shader('#stage', 'liquid-aurora', { c1: '#06070c', c2: '#14254a', c3: '#5e9eff', speed: 0.9 });
if (window.lucide) lucide.createIcons();

// 2. Pre-split headlines once for masked per-word / per-char slide-ups
const hookWords = Reel.splitText('#hook-title', 'words');
const outroChars = Reel.splitText('#outro-title', 'chars');
const pointer = Reel.cursor('#stage', { rippleColor: '#5e9eff', showAfter: 1.45, hideAfter: 4.15 });

// 3. Pure-time frame choreography (6.0s reel across 3 non-overlapping acts!)
Reel.run(6.0, (t) => {
  // Act 1 (0.0s -> 1.5s): Kinetic Hook (hides display:none outside [0, 1.5) -> zero cross-act overlap!)
  const s1 = Reel.applyScene('#act-hook', t, 0.0, 1.5, { transition: 'fade-up' });
  if (s1.active) {
    Reel.staggerText(hookWords, t, { start: 0.08, stagger: 0.06, stiffness: 220, damping: 20 });
  }

  // Act 2 (1.5s -> 4.3s): 3D Floating Product UI + Cursor Click + Live Counter
  const s2 = Reel.applyScene('#act-demo', t, 1.5, 4.3, { transition: 'zoom' });
  if (s2.active) {
    const enterSp = Reel.spring(t, { delay: 1.55, stiffness: 165, damping: 18 });
    Reel.rig3D('#product-card', {
      rx: Reel.interpolate(t, [1.5, 2.8, 4.3], [16, 4, -4]),
      ry: Reel.interpolate(t, [1.5, 2.8, 4.3], [-14, 5, 10]),
      scale: 0.86 + 0.14 * enterSp,
      sheenPos: s2.progress
    });
    const cur = pointer.at(t, [
      { t: 1.65, x: 540, y: 860 },
      { t: 2.35, x: 370, y: 640, click: true },
      { t: 3.35, x: 460, y: 760, click: true }
    ]);
    // Trigger UI state change right at t >= 2.35s when cursor clicks!
    document.getElementById('status-pill').textContent = t >= 2.35 ? '⚡ Deployed in 38ms' : 'Ready to deploy';
    Reel.counter('#tps-metric', t, 2.35, 1.1, 42, 318, { suffix: ' tok/s' });
    Reel.typeText('#cli-line', 'aether deploy --edge --zero-cold-start', t, 1.7, 36);
  }

  // Act 3 (4.3s -> 6.0s): Bold Metric / Brand Outro CTA
  const s3 = Reel.applyScene('#act-outro', t, 4.3, 6.0, { transition: 'fade-up' });
  if (s3.active) {
    Reel.staggerText(outroChars, t, { start: 4.38, stagger: 0.024 });
  }
});
```

### Signature Coded Reel Archetypes (Pick One Clean Direction)
1. **Obsidian Product / AI Launch Reel (*Linear / Raycast / Vercel*):** `Carbon.shader(..., 'liquid-aurora' | 'chromatic-glass')` + Act 1 oversized `'Space Grotesk'` kinetic hook -> Act 2 `Reel.rig3D` smoked-glass UI card with `Reel.cursor` click ripple & live state flip + `Reel.typeText` -> Act 3 glowing pill CTA.
2. **Swiss Kinetic Typography Manifesto (*Apple / Stripe Press / Pentagram*):** High-contrast `#F5F2EB` + `#111111` + `#FF4D00` (or `#09090B` + `#FAFAFA`), rhythmic hard cuts (`enterDur: 0.22, exitDur: 0.16`), oversized `'Syne'` / `'Bebas Neue'` / `'Newsreader'` italic words slamming in via `Reel.spring`, live frame/timecode stamps (`00:02:14`) in `'JetBrains Mono'`.
3. **Fintech / Telemetry Proof Reel (*Mercury / Ramp*):** Animated `Craft.sparkline` path draw (`stroke-dasharray` scrubbed via `Reel.interpolate`) + `Reel.counter` tabular KPIs + 3D tilted notification cards stacking with `Reel.spring`.

---

## 2. Mandatory 3-Act Render, Storyboard QA & Studio Audio Workflow
1. Write the complete self-contained HTML reel (`write_file`, e.g. `launch_reel.html`). Keep safe `48px+` padding inside `720×1280` so headlines never touch frame edges.
2. Render `.mp4` + automatic **3-Act DOM QA (`15%`, `50%`, `85%`)** + **3-panel `_storyboard.png`** + ACE-Step 1.5 soundtrack (`auto`, `warm`, `synth`, custom music prompt via `--audio="..."`, or `none`):
   `python render_video.py launch_reel.html launch_reel.mp4 5.5 30 720 1280 auto`
   - Fix any `JS RUNTIME ERROR` or `REEL 3-ACT DOM QA WARNINGS` immediately!
3. Visually verify all 3 acts at once on the auto-stitched storyboard sheet:
   `python inspect_img.py launch_reel_storyboard.png`
   - Apply at most 1 surgical `edit_file` + re-render if framing/contrast needs polish.
4. Always include **both** links in your reply (Stotle shows the MP4 as an inline player):
   - `[Watch MP4 Video](/gen/launch_reel.mp4)`
   - `[Open Interactive Scene](/gen/launch_reel.html)`
