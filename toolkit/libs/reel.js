/* Apostate Carbon Reel & Kinetic Motion Design SDK (window.Reel)
 * Remotion-grade deterministic motion primitives for coded reels, launch videos,
 * kinetic typography, 3D UI product walkthroughs, choreographed cursor clicks,
 * and multi-scene transitions — 100% pure functions of `t` (seconds) so
 * `render_video.py` exports razor-sharp 24/30/60fps H.264 MP4s with zero jitter.
 */
(function (global) {
  'use strict';

  let stylesReady = false;
  function ensureStyles() {
    if (stylesReady || typeof document === 'undefined') return;
    stylesReady = true;
    const st = document.createElement('style');
    st.id = 'bc-reel-sdk-styles';
    st.textContent = `
      .reel-mask {
        display: inline-block;
        overflow: hidden;
        vertical-align: bottom;
        padding-bottom: 0.08em;
        margin-bottom: -0.08em;
      }
      .reel-token {
        display: inline-block;
        will-change: transform, opacity;
      }
      .reel-3d-stage {
        perspective: 1300px;
        transform-style: preserve-3d;
      }
      .reel-3d-card {
        position: relative;
        transform-style: preserve-3d;
        will-change: transform;
      }
      .reel-3d-sheen {
        position: absolute;
        inset: 0;
        border-radius: inherit;
        pointer-events: none;
        background: linear-gradient(
          115deg,
          transparent 20%,
          rgba(255, 255, 255, 0.16) 48%,
          rgba(255, 255, 255, 0.02) 56%,
          transparent 80%
        );
        background-size: 240% 240%;
        mix-blend-mode: screen;
        z-index: 20;
      }
      .reel-cursor-root {
        position: absolute;
        top: 0;
        left: 0;
        opacity: 0;
        pointer-events: none;
        z-index: 9000;
        will-change: transform, opacity;
      }
      .reel-cursor-ripple {
        position: absolute;
        top: -22px;
        left: -22px;
        width: 44px;
        height: 44px;
        border-radius: 50%;
        border: 2.5px solid var(--reel-ripple-color, #5e9eff);
        box-shadow: 0 0 18px var(--reel-ripple-color, rgba(94, 158, 255, 0.65));
        opacity: 0;
        transform: scale(0.2);
        pointer-events: none;
      }
      .reel-caret {
        display: inline-block;
        width: 0.52ch;
        height: 1.05em;
        vertical-align: -0.15em;
        margin-left: 2px;
        background: currentColor;
      }
    `;
    document.head.appendChild(st);
  }

  /* ------------------------------------------------------------------------
   * 1. DETERMINISTIC EASINGS, MULTI-STOP INTERPOLATION & REMOTION SPRING()
   * ------------------------------------------------------------------------ */
  const EASE = {
    linear: (x) => x,
    outQuad: (x) => 1 - (1 - x) * (1 - x),
    outCubic: (x) => 1 - Math.pow(1 - x, 3),
    inCubic: (x) => x * x * x,
    inOutCubic: (x) => (x < 0.5 ? 4 * x * x * x : 1 - Math.pow(-2 * x + 2, 3) / 2),
    outQuart: (x) => 1 - Math.pow(1 - x, 4),
    inOutQuart: (x) => (x < 0.5 ? 8 * Math.pow(x, 4) : 1 - Math.pow(-2 * x + 2, 4) / 2),
    outExpo: (x) => (x >= 1 ? 1 : 1 - Math.pow(2, -10 * x)),
    inOutExpo: (x) =>
      x <= 0 ? 0 : x >= 1 ? 1 : x < 0.5 ? Math.pow(2, 20 * x - 10) / 2 : (2 - Math.pow(2, -20 * x + 10)) / 2,
    backOut: (x) => {
      const c1 = 1.70158;
      const c3 = c1 + 1;
      return 1 + c3 * Math.pow(x - 1, 3) + c1 * Math.pow(x - 1, 2);
    },
  };

  function clamp(v, lo = 0, hi = 1) {
    return Math.min(hi, Math.max(lo, v));
  }

  function interpolate(t, inputRange, outputRange, easeName = 'outCubic') {
    if (!Array.isArray(inputRange) || !Array.isArray(outputRange) || inputRange.length < 2) return outputRange[0] || 0;
    const fn = typeof easeName === 'function' ? easeName : EASE[easeName] || EASE.outCubic;
    if (t <= inputRange[0]) return outputRange[0];
    const last = inputRange.length - 1;
    if (t >= inputRange[last]) return outputRange[last];
    for (let i = 0; i < last; i++) {
      const t0 = inputRange[i];
      const t1 = inputRange[i + 1];
      if (t >= t0 && t <= t1) {
        const span = Math.max(1e-6, t1 - t0);
        const raw = clamp((t - t0) / span, 0, 1);
        const k = fn(raw);
        return outputRange[i] + (outputRange[i + 1] - outputRange[i]) * k;
      }
    }
    return outputRange[last];
  }

  // Analytical closed-form damped harmonic spring (pure function of t!)
  function spring(t, opts = {}) {
    const dt = t - (opts.delay || 0);
    const from = opts.from ?? 0;
    const to = opts.to ?? 1;
    if (dt <= 0) return from;

    const m = Math.max(0.1, opts.mass ?? 1);
    const k = Math.max(1, opts.stiffness ?? 175);
    const c = Math.max(0.1, opts.damping ?? 18);
    const w0 = Math.sqrt(k / m);
    const zeta = c / (2 * Math.sqrt(k * m));

    let env;
    if (zeta < 1) {
      const wd = w0 * Math.sqrt(1 - zeta * zeta);
      env = 1 - Math.exp(-zeta * w0 * dt) * (Math.cos(wd * dt) + ((zeta * w0) / wd) * Math.sin(wd * dt));
    } else {
      env = 1 - (1 + w0 * dt) * Math.exp(-w0 * dt);
    }
    if (opts.overshootClamping) env = clamp(env, 0, 1);
    return from + (to - from) * env;
  }

  function hash(n) {
    const s = Math.sin(n * 127.1 + 311.7) * 43758.5453123;
    return s - Math.floor(s);
  }

  /* ------------------------------------------------------------------------
   * 2. MULTI-SCENE SEQUENCER (ZERO CROSS-SCENE OVERLAP IN DOM QA!)
   * ------------------------------------------------------------------------ */
  function scene(t, start, end, opts = {}) {
    const enterDur = opts.enterDur ?? 0.42;
    const exitDur = opts.exitDur ?? 0.32;
    const active = t >= start && t < end;
    if (!active) {
      return { active: false, localT: 0, progress: 0, enter: 0, exit: 0, opacity: 0 };
    }
    const localT = t - start;
    const span = Math.max(1e-4, end - start);
    const progress = clamp(localT / span, 0, 1);
    const enter = enterDur > 0 ? EASE.outExpo(clamp(localT / enterDur, 0, 1)) : 1;
    const exit = exitDur > 0 ? EASE.inCubic(clamp((t - (end - exitDur)) / exitDur, 0, 1)) : 0;
    const opacity = clamp(enter * (1 - exit), 0, 1);
    return { active: true, localT, progress, enter, exit, opacity };
  }

  function applyScene(elOrSel, t, start, end, opts = {}) {
    const el = typeof elOrSel === 'string' ? document.querySelector(elOrSel) : elOrSel;
    if (!el) return { active: false, localT: 0, progress: 0 };
    const st = scene(t, start, end, opts);
    if (!st.active) {
      el.style.display = 'none';
      return st;
    }
    el.style.display = opts.display || 'flex';
    const mode = opts.transition || 'fade-up';
    el.style.opacity = st.opacity.toFixed(4);

    if (mode === 'fade-up') {
      const yIn = (1 - st.enter) * (opts.distance ?? 42);
      const yOut = -st.exit * (opts.exitDistance ?? 28);
      const sc = 0.96 + 0.04 * st.enter - 0.02 * st.exit;
      el.style.transform = `translate3d(0, ${(yIn + yOut).toFixed(1)}px, 0) scale(${sc.toFixed(4)})`;
    } else if (mode === 'whip-left') {
      const xIn = (1 - st.enter) * 180;
      const xOut = -st.exit * 180;
      el.style.transform = `translate3d(${(xIn + xOut).toFixed(1)}px, 0, 0)`;
    } else if (mode === 'zoom') {
      const sc = 0.84 + 0.16 * st.enter + 0.12 * st.exit;
      el.style.transform = `scale(${sc.toFixed(4)})`;
    } else {
      el.style.transform = 'none';
    }
    return st;
  }

  /* ------------------------------------------------------------------------
   * 3. MASKED KINETIC TYPOGRAPHY (APPLE / LINEAR / REMOTION SPLIT REVEALS)
   * ------------------------------------------------------------------------ */
  function splitText(elOrSel, mode = 'words') {
    ensureStyles();
    const el = typeof elOrSel === 'string' ? document.querySelector(elOrSel) : elOrSel;
    if (!el) return [];
    if (el._reelTokens) return el._reelTokens;

    const raw = (el.textContent || '').trim();
    el.innerHTML = '';
    const tokens = [];

    if (mode === 'chars') {
      Array.from(raw).forEach((ch) => {
        if (ch === ' ') {
          el.appendChild(document.createTextNode(' '));
          return;
        }
        const mask = document.createElement('span');
        mask.className = 'reel-mask';
        const inner = document.createElement('span');
        inner.className = 'reel-token';
        inner.textContent = ch;
        mask.appendChild(inner);
        el.appendChild(mask);
        tokens.push(inner);
      });
    } else {
      const words = raw.split(/\s+/);
      words.forEach((w, idx) => {
        const mask = document.createElement('span');
        mask.className = 'reel-mask';
        const inner = document.createElement('span');
        inner.className = 'reel-token';
        inner.textContent = w;
        mask.appendChild(inner);
        el.appendChild(mask);
        if (idx < words.length - 1) el.appendChild(document.createTextNode(' '));
        tokens.push(inner);
      });
    }
    el._reelTokens = tokens;
    return tokens;
  }

  function staggerText(elOrTokens, t, opts = {}) {
    const tokens = Array.isArray(elOrTokens) ? elOrTokens : splitText(elOrTokens, opts.mode || 'words');
    const start = opts.start ?? 0;
    const stagger = opts.stagger ?? 0.055;
    const yPct = opts.yPercent ?? 112;
    const useSpring = opts.spring !== false;

    for (let i = 0; i < tokens.length; i++) {
      const delay = start + i * stagger;
      const p = useSpring
        ? spring(t, { delay, stiffness: opts.stiffness ?? 210, damping: opts.damping ?? 22, overshootClamping: true })
        : interpolate(t, [delay, delay + (opts.duration ?? 0.45)], [0, 1], 'outExpo');
      const y = (1 - p) * yPct;
      tokens[i].style.transform = `translate3d(0, ${y.toFixed(1)}%, 0)`;
      tokens[i].style.opacity = clamp(p * 1.35, 0, 1).toFixed(3);
    }
  }

  /* ------------------------------------------------------------------------
   * 4. 3D FLOATING PRODUCT UI RIG & CHOREOGRAPHED STUDIO CURSOR
   * ------------------------------------------------------------------------ */
  function rig3D(elOrSel, opts = {}) {
    ensureStyles();
    const el = typeof elOrSel === 'string' ? document.querySelector(elOrSel) : elOrSel;
    if (!el) return;
    el.classList.add('reel-3d-card');
    if (el.parentElement) el.parentElement.classList.add('reel-3d-stage');

    let sheen = el.querySelector(':scope > .reel-3d-sheen');
    if (!sheen && opts.sheen !== false) {
      sheen = document.createElement('div');
      sheen.className = 'reel-3d-sheen';
      el.appendChild(sheen);
    }

    const rx = opts.rx ?? 0;
    const ry = opts.ry ?? 0;
    const rz = opts.rz ?? 0;
    const x = opts.x ?? 0;
    const y = opts.y ?? 0;
    const sc = opts.scale ?? 1;
    el.style.transform =
      `translate3d(${x.toFixed(1)}px, ${y.toFixed(1)}px, 0) ` +
      `rotateX(${rx.toFixed(2)}deg) rotateY(${ry.toFixed(2)}deg) rotateZ(${rz.toFixed(2)}deg) scale(${sc.toFixed(4)})`;

    if (sheen && opts.sheenPos !== undefined) {
      const pos = clamp(opts.sheenPos, 0, 1) * 100;
      sheen.style.backgroundPosition = `${pos.toFixed(1)}% ${pos.toFixed(1)}%`;
    }
  }

  function cursor(stageOrSel, opts = {}) {
    ensureStyles();
    const stage = (typeof stageOrSel === 'string' ? document.querySelector(stageOrSel) : stageOrSel) || document.body;
    if (getComputedStyle(stage).position === 'static') stage.style.position = 'relative';

    const root = document.createElement('div');
    root.className = 'reel-cursor-root';
    root.setAttribute('aria-hidden', 'true');
    if (opts.rippleColor) root.style.setProperty('--reel-ripple-color', opts.rippleColor);

    const size = opts.size || 30;
    root.innerHTML =
      `<div class="reel-cursor-ripple"></div>` +
      `<svg width="${size}" height="${size}" viewBox="0 0 28 28" fill="none" style="filter:drop-shadow(0 6px 12px rgba(0,0,0,0.45))">` +
      `<path d="M5.2 3.2L22.8 11.4C24.1 12.0 24.0 13.9 22.6 14.3L15.1 16.5L11.7 23.5C11.1 24.8 9.2 24.6 8.9 23.2L3.6 4.7C3.3 3.5 4.2 2.7 5.2 3.2Z" fill="${opts.fill || '#ffffff'}" stroke="${opts.stroke || '#090b10'}" stroke-width="1.8" stroke-linejoin="round"/>` +
      `</svg>`;
    stage.appendChild(root);
    const rippleEl = root.querySelector('.reel-cursor-ripple');
    const svgEl = root.querySelector('svg');

    return {
      el: root,
      at(t, waypoints = []) {
        if (!waypoints.length) return { x: 0, y: 0, clicking: false };
        if (opts.showAfter !== undefined && t < opts.showAfter) {
          root.style.opacity = '0';
          return { x: waypoints[0].x, y: waypoints[0].y, clicking: false };
        }
        if (opts.hideAfter !== undefined && t > opts.hideAfter) {
          root.style.opacity = '0';
          return { x: waypoints[waypoints.length - 1].x, y: waypoints[waypoints.length - 1].y, clicking: false };
        }
        root.style.opacity = '1';

        let x = waypoints[0].x;
        let y = waypoints[0].y;
        const last = waypoints.length - 1;
        if (t >= waypoints[last].t) {
          x = waypoints[last].x;
          y = waypoints[last].y;
        } else {
          for (let i = 0; i < last; i++) {
            const a = waypoints[i];
            const b = waypoints[i + 1];
            if (t >= a.t && t <= b.t) {
              const p = EASE.inOutCubic(clamp((t - a.t) / Math.max(1e-4, b.t - a.t), 0, 1));
              x = a.x + (b.x - a.x) * p;
              y = a.y + (b.y - a.y) * p;
              break;
            }
          }
        }

        // Evaluate nearest preceding click impulse
        let clickScale = 1;
        let rippleOp = 0;
        let rippleSc = 0.2;
        let clicking = false;
        for (let i = 0; i < waypoints.length; i++) {
          if (!waypoints[i].click) continue;
          const dt = t - waypoints[i].t;
          if (dt >= 0 && dt <= 0.48) {
            clicking = dt < 0.16;
            clickScale = dt < 0.12 ? 1 - 0.18 * Math.sin((dt / 0.12) * Math.PI) : 1;
            const rp = clamp(dt / 0.45, 0, 1);
            rippleSc = 0.25 + EASE.outQuart(rp) * 1.65;
            rippleOp = (1 - rp) * 0.92;
          }
        }

        root.style.transform = `translate3d(${x.toFixed(1)}px, ${y.toFixed(1)}px, 0)`;
        svgEl.style.transform = `scale(${clickScale.toFixed(3)})`;
        rippleEl.style.opacity = rippleOp.toFixed(3);
        rippleEl.style.transform = `scale(${rippleSc.toFixed(3)})`;
        return { x, y, clicking };
      },
    };
  }

  /* ------------------------------------------------------------------------
   * 5. DETERMINISTIC CODE/TEXT TYPER, COUNTERS & DUAL-MODE LOOP RUNNER
   * ------------------------------------------------------------------------ */
  function typeText(elOrSel, fullText, t, start = 0, cps = 38) {
    ensureStyles();
    const el = typeof elOrSel === 'string' ? document.querySelector(elOrSel) : elOrSel;
    if (!el) return;
    const elapsed = Math.max(0, t - start);
    const count = clamp(Math.floor(elapsed * cps), 0, fullText.length);
    const done = count >= fullText.length;
    const blinkOn = !done || Math.floor(t * 2.5) % 2 === 0;
    el.textContent = fullText.slice(0, count);
    if (blinkOn) {
      const caret = document.createElement('span');
      caret.className = 'reel-caret';
      caret.setAttribute('aria-hidden', 'true');
      el.appendChild(caret);
    }
  }

  function counter(elOrSel, t, start, dur, from, to, opts = {}) {
    const el = typeof elOrSel === 'string' ? document.querySelector(elOrSel) : elOrSel;
    if (!el) return;
    const v = interpolate(t, [start, start + dur], [from, to], opts.ease || 'outExpo');
    const dec = opts.decimals ?? 0;
    const formatted = v.toLocaleString('en-US', { minimumFractionDigits: dec, maximumFractionDigits: dec });
    el.textContent = (opts.prefix || '') + formatted + (opts.suffix || '');
  }

  function run(durationSec, renderFn) {
    const dur = Math.max(0.5, durationSec || 5);
    global.__renderFrame = function (tSec, frameIdx, fps) {
      if (global.Carbon && typeof global.Carbon.setTime === 'function') {
        global.Carbon.setTime(tSec);
      }
      renderFn(tSec, frameIdx || 0, fps || 30, dur);
    };
    // Render initial state so fonts/DOM settle cleanly
    global.__renderFrame(0, 0, 30);

    if (!global.__BC_VIDEO_CAPTURE && typeof requestAnimationFrame === 'function') {
      const t0 = performance.now();
      const loop = (now) => {
        const t = ((now - t0) / 1000) % dur;
        global.__renderFrame(t, Math.floor(t * 30), 30);
        requestAnimationFrame(loop);
      };
      requestAnimationFrame(loop);
    }
  }

  global.Reel = {
    ease: EASE,
    clamp,
    interpolate,
    spring,
    hash,
    scene,
    applyScene,
    splitText,
    staggerText,
    rig3D,
    cursor,
    typeText,
    counter,
    run,
  };
})(typeof window !== 'undefined' ? window : this);
