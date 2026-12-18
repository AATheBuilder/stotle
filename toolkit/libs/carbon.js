/* Apostate Carbon Web Studio SDK (window.Carbon)
 * Frontier-grade offline optical WebGL shaders, cursor-tracking spotlight borders,
 * spring magnetic buttons, 3D tilt glare, progressive scroll choreography,
 * kinetic tabular counters, seamless marquees, interactive tabs/accordions,
 * and a live Cmd/Ctrl+K command palette — zero external dependencies.
 */
(function (global) {
  'use strict';

  const STATE = {
    styleInjected: false,
    scrollBound: false,
    mx: 0.5,
    my: 0.5,
    tx: 0.5,
    ty: 0.5,
    scrollY: 0,
    scrollProgress: 0,
    parallaxItems: [],
    shaders: [],
  };

  function hexToRgb01(hex, fallback) {
    if (!hex || typeof hex !== 'string') return fallback || [0.05, 0.06, 0.1];
    let h = hex.trim().replace(/^#/, '');
    if (h.length === 3) h = h[0] + h[0] + h[1] + h[1] + h[2] + h[2];
    const n = parseInt(h, 16);
    if (Number.isNaN(n)) return fallback || [0.05, 0.06, 0.1];
    return [((n >> 16) & 255) / 255, ((n >> 8) & 255) / 255, (n & 255) / 255];
  }

  function injectBaseStyles() {
    if (STATE.styleInjected || typeof document === 'undefined') return;
    STATE.styleInjected = true;
    const st = document.createElement('style');
    st.id = 'bc-carbon-sdk-styles';
    st.textContent = `
      :root { --cb-scroll-y: 0px; --cb-scroll-progress: 0; }
      .cb-spotlight { position: relative; min-width: 0; }
      .cb-spotlight::before {
        content: "";
        position: absolute;
        inset: 0;
        border-radius: inherit;
        padding: 1px;
        background: radial-gradient(
          var(--cb-spot-radius, 420px) circle at var(--cb-mx, -999px) var(--cb-my, -999px),
          var(--cb-spot-color, rgba(255, 255, 255, 0.34)),
          transparent 45%
        );
        -webkit-mask: linear-gradient(#000 0 0) content-box, linear-gradient(#000 0 0);
        -webkit-mask-composite: xor;
        mask-composite: exclude;
        pointer-events: none;
        opacity: var(--cb-spot-alpha, 0);
        transition: opacity 240ms ease;
        z-index: 2;
      }
      .cb-spotlight::after {
        content: "";
        position: absolute;
        inset: 0;
        border-radius: inherit;
        background: radial-gradient(
          calc(var(--cb-spot-radius, 420px) * 1.15) circle at var(--cb-mx, -999px) var(--cb-my, -999px),
          var(--cb-spot-fill, rgba(255, 255, 255, 0.045)),
          transparent 50%
        );
        pointer-events: none;
        opacity: var(--cb-spot-alpha, 0);
        transition: opacity 240ms ease;
        z-index: 1;
      }
      .cb-spotlight:hover { --cb-spot-alpha: 1; }
      [data-cb-reveal-ready="1"] {
        opacity: 0;
        transform: translate3d(0, var(--cb-reveal-y, 22px), 0);
        transition:
          opacity 680ms cubic-bezier(0.16, 1, 0.3, 1) var(--cb-reveal-delay, 0ms),
          transform 680ms cubic-bezier(0.16, 1, 0.3, 1) var(--cb-reveal-delay, 0ms);
        will-change: opacity, transform;
      }
      [data-cb-reveal-ready="1"].cb-in {
        opacity: 1 !important;
        transform: translate3d(0, 0, 0) !important;
      }
      @media (prefers-reduced-motion: reduce) {
        [data-cb-reveal-ready="1"] { opacity: 1 !important; transform: none !important; transition: none !important; }
      }
      .cb-marquee-wrap {
        overflow: hidden;
        display: flex;
        width: 100%;
        mask-image: linear-gradient(90deg, transparent 0%, #000 7%, #000 93%, transparent 100%);
        -webkit-mask-image: linear-gradient(90deg, transparent 0%, #000 7%, #000 93%, transparent 100%);
      }
      .cb-marquee-track {
        display: flex;
        flex-shrink: 0;
        align-items: center;
        gap: var(--cb-marquee-gap, 2.5rem);
        padding-right: var(--cb-marquee-gap, 2.5rem);
        animation: cbMarqueeScroll var(--cb-marquee-dur, 28s) linear infinite;
        will-change: transform;
      }
      .cb-marquee-wrap:hover .cb-marquee-track { animation-play-state: paused; }
      @keyframes cbMarqueeScroll {
        from { transform: translate3d(0, 0, 0); }
        to { transform: translate3d(-100%, 0, 0); }
      }
      .cb-cmdk-backdrop {
        position: fixed;
        inset: 0;
        z-index: 99990;
        display: none;
        align-items: flex-start;
        justify-content: center;
        padding: min(14vh, 7rem) 1rem 1rem;
        background: rgba(5, 6, 10, 0.68);
        backdrop-filter: blur(16px);
        -webkit-backdrop-filter: blur(16px);
      }
      .cb-cmdk-backdrop.cb-open { display: flex; }
      .cb-cmdk-dialog {
        width: min(36rem, 100%);
        border-radius: 1rem;
        background: rgba(16, 18, 26, 0.96);
        border: 1px solid rgba(255, 255, 255, 0.14);
        box-shadow: 0 28px 70px -12px rgba(0, 0, 0, 0.65), inset 0 1px 0 rgba(255, 255, 255, 0.12);
        color: #f4f6fb;
        font-family: 'Inter', 'Manrope', system-ui, sans-serif;
        overflow: hidden;
      }
      .cb-cmdk-input-row {
        display: flex;
        align-items: center;
        gap: 0.65rem;
        padding: 0.85rem 1rem;
        border-bottom: 1px solid rgba(255, 255, 255, 0.08);
      }
      .cb-cmdk-input {
        flex: 1;
        background: transparent;
        border: none;
        outline: none;
        color: #ffffff;
        font-size: 0.95rem;
        font-family: inherit;
      }
      .cb-cmdk-input::placeholder { color: rgba(255, 255, 255, 0.42); }
      .cb-cmdk-kbd {
        font-family: 'JetBrains Mono', 'IBM Plex Mono', monospace;
        font-size: 0.7rem;
        padding: 0.16rem 0.42rem;
        border-radius: 0.35rem;
        background: rgba(255, 255, 255, 0.08);
        color: rgba(255, 255, 255, 0.65);
        border: 1px solid rgba(255, 255, 255, 0.1);
      }
      .cb-cmdk-list {
        max-height: 18rem;
        overflow-y: auto;
        padding: 0.45rem;
      }
      .cb-cmdk-item {
        width: 100%;
        display: flex;
        align-items: center;
        justify-content: space-between;
        gap: 0.75rem;
        padding: 0.62rem 0.75rem;
        border: none;
        border-radius: 0.6rem;
        background: transparent;
        color: rgba(255, 255, 255, 0.86);
        font-family: inherit;
        font-size: 0.88rem;
        text-align: left;
        cursor: pointer;
      }
      .cb-cmdk-item:hover, .cb-cmdk-item.cb-active {
        background: rgba(255, 255, 255, 0.09);
        color: #ffffff;
      }
      .cb-cmdk-sub {
        font-size: 0.75rem;
        color: rgba(255, 255, 255, 0.45);
      }
    `;
    document.head.appendChild(st);
  }

  /* ------------------------------------------------------------------------
   * 1. OPTICAL WEBGL FRAGMENT SHADER PRESETS + AUTOMATIC CANVAS2D FALLBACK
   * ------------------------------------------------------------------------ */
  const VERT_SRC = `
    attribute vec2 a_pos;
    varying vec2 v_uv;
    void main() {
      v_uv = a_pos * 0.5 + 0.5;
      gl_Position = vec4(a_pos, 0.0, 1.0);
    }
  `;

  const GLSL_HEADER = `
    precision highp float;
    varying vec2 v_uv;
    uniform vec2 u_resolution;
    uniform vec2 u_mouse;
    uniform float u_time;
    uniform float u_scroll;
    uniform float u_grain;
    uniform vec3 u_c1;
    uniform vec3 u_c2;
    uniform vec3 u_c3;

    float cbHash(vec2 p) {
      p = fract(p * vec2(123.34, 456.21));
      p += dot(p, p + 45.32);
      return fract(p.x * p.y);
    }
    float cbNoise(vec2 p) {
      vec2 i = floor(p);
      vec2 f = fract(p);
      f = f * f * (3.0 - 2.0 * f);
      float a = cbHash(i);
      float b = cbHash(i + vec2(1.0, 0.0));
      float c = cbHash(i + vec2(0.0, 1.0));
      float d = cbHash(i + vec2(1.0, 1.0));
      return mix(mix(a, b, f.x), mix(c, d, f.x), f.y);
    }
    float cbFbm(vec2 p) {
      float v = 0.0;
      float a = 0.5;
      mat2 rot = mat2(0.8, -0.6, 0.6, 0.8);
      for (int i = 0; i < 5; i++) {
        v += a * cbNoise(p);
        p = rot * p * 2.03 + vec2(1.7, 9.2);
        a *= 0.5;
      }
      return v;
    }
  `;

  const SHADER_PRESETS = {
    'liquid-aurora': `
      void main() {
        vec2 uv = v_uv;
        float aspect = u_resolution.x / max(u_resolution.y, 1.0);
        vec2 p = (uv - 0.5) * vec2(aspect, 1.0);
        vec2 m = (u_mouse - 0.5) * vec2(aspect, 1.0);
        float dist = length(p - m);
        p += (p - m) * (-0.14 * exp(-dist * 3.2));

        float t = u_time * 0.22;
        vec2 q = vec2(cbFbm(p * 1.6 + vec2(0.0, t)), cbFbm(p * 1.6 + vec2(5.2, -t * 0.8)));
        vec2 r = vec2(cbFbm(p * 2.1 + 3.2 * q + vec2(1.7, 9.2) + 0.15 * t), cbFbm(p * 2.1 + 3.2 * q + vec2(8.3, 2.8) - 0.12 * t));
        float f = cbFbm(p * 1.8 + 2.6 * r - u_scroll * 0.35);

        vec3 col = mix(u_c1, u_c2, clamp(f * f * 2.8, 0.0, 1.0));
        col = mix(col, u_c3, clamp(length(r.x) * 0.92 * smoothstep(0.22, 0.85, f), 0.0, 1.0));
        col += u_c3 * 0.24 * exp(-dist * 3.6);
        col += (cbHash(uv * u_resolution + fract(u_time)) - 0.5) * u_grain;
        gl_FragColor = vec4(col, 1.0);
      }
    `,
    'chromatic-glass': `
      void main() {
        vec2 uv = v_uv;
        float aspect = u_resolution.x / max(u_resolution.y, 1.0);
        vec2 p = (uv - 0.5) * vec2(aspect, 1.0);
        vec2 m = (u_mouse - 0.5) * vec2(aspect, 1.0);
        float d = length(p - m);
        float lens = exp(-d * 3.8) * 0.12;
        float t = u_time * 0.35;

        float wR = sin((p.x + lens) * 6.0 + cbFbm(p * 2.2 + t * 0.4) * 5.0 + t);
        float wG = sin(p.x * 6.0 + cbFbm(p * 2.2 + t * 0.4 + 0.03) * 5.0 + t + 0.18);
        float wB = sin((p.x - lens) * 6.0 + cbFbm(p * 2.2 + t * 0.4 + 0.06) * 5.0 + t + 0.36);
        vec3 spec = vec3(wR, wG, wB) * 0.5 + 0.5;
        spec = pow(spec, vec3(3.2));

        vec3 base = mix(u_c1, u_c2, uv.y * 0.75 + 0.25 * cbNoise(p * 2.0));
        vec3 col = base + spec * mix(u_c2, u_c3, 0.65) * 0.62;
        col += u_c3 * 0.18 * exp(-d * 5.0);
        col += (cbHash(uv * u_resolution + fract(u_time)) - 0.5) * u_grain;
        gl_FragColor = vec4(col, 1.0);
      }
    `,
    'topo-contours': `
      void main() {
        vec2 uv = v_uv;
        float aspect = u_resolution.x / max(u_resolution.y, 1.0);
        vec2 p = (uv - 0.5) * vec2(aspect, 1.0) * 2.4;
        vec2 m = (u_mouse - 0.5) * vec2(aspect, 1.0) * 2.4;
        float d = length(p - m);
        float elev = cbFbm(p * 0.95 + vec2(u_time * 0.05, -u_scroll * 0.4)) + 0.22 * exp(-d * 1.6);

        float bands = fract(elev * 14.0);
        float line = smoothstep(0.06, 0.0, abs(bands - 0.5) - 0.44);
        float major = smoothstep(0.05, 0.0, abs(fract(elev * 3.5) - 0.5) - 0.46);

        vec3 col = mix(u_c1, u_c2, clamp(elev * 0.85, 0.0, 1.0));
        col = mix(col, u_c3, line * 0.26 + major * 0.55);
        col += (cbHash(uv * u_resolution) - 0.5) * u_grain;
        gl_FragColor = vec4(col, 1.0);
      }
    `,
    'halftone-matrix': `
      void main() {
        vec2 frag = v_uv * u_resolution;
        float cell = 10.0;
        vec2 gridUv = (floor(frag / cell) + 0.5) * cell / u_resolution;
        float aspect = u_resolution.x / max(u_resolution.y, 1.0);
        vec2 p = (gridUv - 0.5) * vec2(aspect, 1.0);
        vec2 m = (u_mouse - 0.5) * vec2(aspect, 1.0);

        float ripple = sin(length(p - m) * 18.0 - u_time * 2.4) * exp(-length(p - m) * 2.6);
        float field = cbFbm(p * 2.4 + u_time * 0.14) + ripple * 0.35;
        vec2 local = fract(frag / cell) - 0.5;
        float radius = clamp(field * 0.58, 0.06, 0.46);
        float dotMask = smoothstep(radius + 0.06, radius - 0.06, length(local));

        vec3 dotCol = mix(u_c2, u_c3, clamp(field, 0.0, 1.0));
        vec3 col = mix(u_c1, dotCol, dotMask * 0.85);
        gl_FragColor = vec4(col, 1.0);
      }
    `,
    'nebula-grid': `
      void main() {
        vec2 uv = v_uv;
        float aspect = u_resolution.x / max(u_resolution.y, 1.0);
        vec2 p = (uv - 0.5) * vec2(aspect, 1.0);
        float horizon = 0.42;
        vec3 col = mix(u_c1, u_c2, smoothstep(1.0, 0.2, uv.y));
        float neb = cbFbm(p * 2.6 + vec2(u_time * 0.06, 0.0));
        col += u_c3 * pow(neb, 2.4) * 0.42;

        if (uv.y < horizon) {
          float z = 0.18 / max(horizon - uv.y + 0.015, 0.015);
          float x = (uv.x - 0.5 + (u_mouse.x - 0.5) * 0.25) * z * aspect;
          float gx = smoothstep(0.06, 0.0, abs(fract(x) - 0.5) - 0.46);
          float gz = smoothstep(0.07, 0.0, abs(fract(z - u_time * 0.85) - 0.5) - 0.45);
          float fade = exp(-(horizon - uv.y) * 3.5) * smoothstep(0.0, 0.12, horizon - uv.y);
          col = mix(col, u_c3, clamp((gx + gz) * (1.0 - fade * 0.35) * 0.55, 0.0, 0.85));
        }
        col += (cbHash(uv * u_resolution) - 0.5) * u_grain;
        gl_FragColor = vec4(col, 1.0);
      }
    `,
    'warm-silk': `
      void main() {
        vec2 uv = v_uv;
        float aspect = u_resolution.x / max(u_resolution.y, 1.0);
        vec2 p = (uv - 0.5) * vec2(aspect, 1.0);
        vec2 m = (u_mouse - 0.5) * vec2(aspect, 1.0);
        float t = u_time * 0.16;
        float w1 = cbFbm(p * 1.45 + vec2(t, -t * 0.6));
        float w2 = cbFbm(p * 2.2 + vec2(w1 * 1.8) - m * 0.22);
        vec3 col = mix(u_c1, u_c2, smoothstep(0.22, 0.82, w2));
        col = mix(col, u_c3, pow(smoothstep(0.45, 0.95, w1 * w2 * 1.7), 1.8) * 0.42);
        col += (cbHash(uv * u_resolution) - 0.5) * u_grain;
        gl_FragColor = vec4(col, 1.0);
      }
    `,
  };

  const PRESET_DEFAULTS = {
    'liquid-aurora': { c1: '#06070b', c2: '#13203b', c3: '#4f8cff', grain: 0.03 },
    'chromatic-glass': { c1: '#07080d', c2: '#1b1636', c3: '#38bdf8', grain: 0.028 },
    'topo-contours': { c1: '#0b0c0e', c2: '#171b22', c3: '#ff5a1f', grain: 0.025 },
    'halftone-matrix': { c1: '#121211', c2: '#2a2926', c3: '#ff4d00', grain: 0.0 },
    'nebula-grid': { c1: '#06040e', c2: '#1a0b2e', c3: '#00f0ff', grain: 0.03 },
    'warm-silk': { c1: '#f6f2ea', c2: '#ebe1d1', c3: '#c96a42', grain: 0.022 },
  };

  function resolveCanvas(target) {
    const el = typeof target === 'string' ? document.querySelector(target) : target;
    if (!el) return null;
    if (el.tagName && el.tagName.toLowerCase() === 'canvas') return el;
    const c = document.createElement('canvas');
    c.style.cssText = 'position:absolute;inset:0;width:100%;height:100%;display:block;pointer-events:none;';
    if (getComputedStyle(el).position === 'static') el.style.position = 'relative';
    el.prepend(c);
    return c;
  }

  function startCanvas2DFallback(canvas, colors, speed) {
    const ctx = canvas.getContext('2d');
    if (!ctx) return { destroy() {} };
    let raf = 0;
    const t0 = performance.now();
    const resize = () => {
      const r = canvas.getBoundingClientRect();
      canvas.width = Math.max(2, Math.floor((r.width || window.innerWidth) * 0.5));
      canvas.height = Math.max(2, Math.floor((r.height || window.innerHeight) * 0.5));
    };
    resize();
    window.addEventListener('resize', resize);
    const draw = (now) => {
      const t = ((now - t0) / 1000) * speed;
      const w = canvas.width;
      const h = canvas.height;
      ctx.fillStyle = colors[0];
      ctx.fillRect(0, 0, w, h);
      const gx = w * (0.5 + 0.25 * Math.cos(t * 0.7));
      const gy = h * (0.5 + 0.22 * Math.sin(t * 0.5));
      const g = ctx.createRadialGradient(gx, gy, 4, gx, gy, Math.max(w, h) * 0.72);
      g.addColorStop(0, colors[2]);
      g.addColorStop(0.5, colors[1]);
      g.addColorStop(1, colors[0]);
      ctx.globalAlpha = 0.78;
      ctx.fillStyle = g;
      ctx.fillRect(0, 0, w, h);
      ctx.globalAlpha = 1;
      raf = requestAnimationFrame(draw);
    };
    raf = requestAnimationFrame(draw);
    return {
      destroy() {
        cancelAnimationFrame(raf);
        window.removeEventListener('resize', resize);
      },
    };
  }

  function shader(target, presetOrOpts, maybeOpts) {
    if (typeof document === 'undefined') return null;
    bindGlobalTrackers();
    const canvas = resolveCanvas(target);
    if (!canvas) return null;

    const presetName = typeof presetOrOpts === 'string' ? presetOrOpts : 'liquid-aurora';
    const opts = (typeof presetOrOpts === 'object' && presetOrOpts ? presetOrOpts : maybeOpts) || {};
    const defs = PRESET_DEFAULTS[presetName] || PRESET_DEFAULTS['liquid-aurora'];

    const c1Hex = opts.c1 || defs.c1;
    const c2Hex = opts.c2 || defs.c2;
    const c3Hex = opts.c3 || defs.c3;
    const speed = opts.speed ?? 1.0;
    const grain = opts.grain ?? defs.grain;
    const bodyGlsl = opts.frag || SHADER_PRESETS[presetName] || SHADER_PRESETS['liquid-aurora'];
    const fragSrc = bodyGlsl.includes('u_resolution') ? bodyGlsl : GLSL_HEADER + bodyGlsl;

    const gl =
      canvas.getContext('webgl', { antialias: false, depth: false, stencil: false, preserveDrawingBuffer: true, powerPreference: 'high-performance' }) ||
      canvas.getContext('experimental-webgl', { preserveDrawingBuffer: true });
    if (!gl) {
      return startCanvas2DFallback(canvas, [c1Hex, c2Hex, c3Hex], speed);
    }

    const compile = (type, src) => {
      const sh = gl.createShader(type);
      gl.shaderSource(sh, src);
      gl.compileShader(sh);
      if (!gl.getShaderParameter(sh, gl.COMPILE_STATUS)) {
        gl.deleteShader(sh);
        return null;
      }
      return sh;
    };

    const vs = compile(gl.VERTEX_SHADER, VERT_SRC);
    const fs = compile(gl.FRAGMENT_SHADER, fragSrc);
    if (!vs || !fs) {
      return startCanvas2DFallback(canvas, [c1Hex, c2Hex, c3Hex], speed);
    }

    const prog = gl.createProgram();
    gl.attachShader(prog, vs);
    gl.attachShader(prog, fs);
    gl.linkProgram(prog);
    if (!gl.getProgramParameter(prog, gl.LINK_STATUS)) {
      return startCanvas2DFallback(canvas, [c1Hex, c2Hex, c3Hex], speed);
    }

    gl.useProgram(prog);
    const buf = gl.createBuffer();
    gl.bindBuffer(gl.ARRAY_BUFFER, buf);
    gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1, -1, 1, -1, -1, 1, -1, 1, 1, -1, 1, 1]), gl.STATIC_DRAW);
    const posLoc = gl.getAttribLocation(prog, 'a_pos');
    gl.enableVertexAttribArray(posLoc);
    gl.vertexAttribPointer(posLoc, 2, gl.FLOAT, false, 0, 0);

    const uRes = gl.getUniformLocation(prog, 'u_resolution');
    const uMouse = gl.getUniformLocation(prog, 'u_mouse');
    const uTime = gl.getUniformLocation(prog, 'u_time');
    const uScroll = gl.getUniformLocation(prog, 'u_scroll');
    const uGrain = gl.getUniformLocation(prog, 'u_grain');
    const uC1 = gl.getUniformLocation(prog, 'u_c1');
    const uC2 = gl.getUniformLocation(prog, 'u_c2');
    const uC3 = gl.getUniformLocation(prog, 'u_c3');

    const rgb1 = hexToRgb01(c1Hex);
    const rgb2 = hexToRgb01(c2Hex);
    const rgb3 = hexToRgb01(c3Hex);

    const resize = () => {
      const rect = canvas.getBoundingClientRect();
      const dpr = Math.min(window.devicePixelRatio || 1, opts.maxDpr || 1.75);
      const w = Math.max(2, Math.floor((rect.width || window.innerWidth) * dpr));
      const h = Math.max(2, Math.floor((rect.height || window.innerHeight) * dpr));
      if (canvas.width !== w || canvas.height !== h) {
        canvas.width = w;
        canvas.height = h;
        gl.viewport(0, 0, w, h);
      }
    };
    resize();
    let ro = null;
    if (typeof ResizeObserver !== 'undefined') {
      ro = new ResizeObserver(resize);
      ro.observe(canvas);
    } else {
      window.addEventListener('resize', resize);
    }

    let raf = 0;
    let manualMode = !!global.__BC_VIDEO_CAPTURE;
    const t0 = performance.now();

    const drawAtTime = (tSec) => {
      if (gl.isContextLost()) return;
      resize();
      STATE.mx += (STATE.tx - STATE.mx) * 0.08;
      STATE.my += (STATE.ty - STATE.my) * 0.08;
      gl.useProgram(prog);
      if (uRes) gl.uniform2f(uRes, canvas.width, canvas.height);
      if (uMouse) gl.uniform2f(uMouse, STATE.mx, 1.0 - STATE.my);
      if (uTime) gl.uniform1f(uTime, tSec * speed);
      if (uScroll) gl.uniform1f(uScroll, STATE.scrollProgress);
      if (uGrain) gl.uniform1f(uGrain, grain);
      if (uC1) gl.uniform3f(uC1, rgb1[0], rgb1[1], rgb1[2]);
      if (uC2) gl.uniform3f(uC2, rgb2[0], rgb2[1], rgb2[2]);
      if (uC3) gl.uniform3f(uC3, rgb3[0], rgb3[1], rgb3[2]);
      gl.drawArrays(gl.TRIANGLES, 0, 6);
    };

    const render = (now) => {
      if (manualMode) return;
      drawAtTime((now - t0) / 1000);
      raf = requestAnimationFrame(render);
    };
    drawAtTime(1.4);
    if (!manualMode) {
      raf = requestAnimationFrame(render);
    }

    const handle = {
      canvas,
      renderAt(tSec) {
        manualMode = true;
        cancelAnimationFrame(raf);
        drawAtTime(tSec);
      },
      setPointer(nx, ny) {
        STATE.tx = nx;
        STATE.ty = ny;
        STATE.mx = nx;
        STATE.my = ny;
      },
      setColors(n1, n2, n3) {
        const a = hexToRgb01(n1, rgb1);
        const b = hexToRgb01(n2, rgb2);
        const c = hexToRgb01(n3, rgb3);
        rgb1[0] = a[0]; rgb1[1] = a[1]; rgb1[2] = a[2];
        rgb2[0] = b[0]; rgb2[1] = b[1]; rgb2[2] = b[2];
        rgb3[0] = c[0]; rgb3[1] = c[1]; rgb3[2] = c[2];
      },
      destroy() {
        cancelAnimationFrame(raf);
        if (ro) ro.disconnect();
        else window.removeEventListener('resize', resize);
      },
    };
    STATE.shaders.push(handle);
    return handle;
  }

  /* ------------------------------------------------------------------------
   * 2. GLOBAL POINTER + SCROLL PROGRESS & PARALLAX ENGINE
   * ------------------------------------------------------------------------ */
  function bindGlobalTrackers() {
    if (STATE.scrollBound || typeof window === 'undefined') return;
    STATE.scrollBound = true;

    window.addEventListener(
      'pointermove',
      (e) => {
        STATE.tx = e.clientX / Math.max(window.innerWidth, 1);
        STATE.ty = e.clientY / Math.max(window.innerHeight, 1);
      },
      { passive: true }
    );

    const updateScroll = () => {
      const sy = window.scrollY || window.pageYOffset || 0;
      const maxS = Math.max(1, (document.documentElement.scrollHeight || 1) - window.innerHeight);
      STATE.scrollY = sy;
      STATE.scrollProgress = Math.min(1, Math.max(0, sy / maxS));
      document.documentElement.style.setProperty('--cb-scroll-y', sy.toFixed(1) + 'px');
      document.documentElement.style.setProperty('--cb-scroll-progress', STATE.scrollProgress.toFixed(4));

      for (let i = 0; i < STATE.parallaxItems.length; i++) {
        const item = STATE.parallaxItems[i];
        const r = item.el.getBoundingClientRect();
        const centerOffset = r.top + r.height * 0.5 - window.innerHeight * 0.5;
        const shift = -centerOffset * item.speed;
        item.el.style.transform = `translate3d(0, ${shift.toFixed(1)}px, 0)`;
      }
    };

    window.addEventListener('scroll', updateScroll, { passive: true });
    window.addEventListener('resize', updateScroll, { passive: true });
    requestAnimationFrame(updateScroll);
  }

  /* ------------------------------------------------------------------------
   * 3. CURSOR SPOTLIGHT BORDERS, MAGNETIC BUTTONS & 3D TILT CARDS
   * ------------------------------------------------------------------------ */
  function spotlight(selector = '.cb-spotlight, [data-spotlight]', opts = {}) {
    injectBaseStyles();
    const cards = Array.from(document.querySelectorAll(selector));
    if (!cards.length) return;
    cards.forEach((el) => {
      el.classList.add('cb-spotlight');
      if (opts.color) el.style.setProperty('--cb-spot-color', opts.color);
      if (opts.fill) el.style.setProperty('--cb-spot-fill', opts.fill);
      if (opts.radius) el.style.setProperty('--cb-spot-radius', opts.radius + 'px');
    });
    window.addEventListener(
      'pointermove',
      (e) => {
        for (let i = 0; i < cards.length; i++) {
          const r = cards[i].getBoundingClientRect();
          if (
            e.clientX >= r.left - 260 &&
            e.clientX <= r.right + 260 &&
            e.clientY >= r.top - 260 &&
            e.clientY <= r.bottom + 260
          ) {
            cards[i].style.setProperty('--cb-mx', (e.clientX - r.left).toFixed(1) + 'px');
            cards[i].style.setProperty('--cb-my', (e.clientY - r.top).toFixed(1) + 'px');
            cards[i].style.setProperty('--cb-spot-alpha', '1');
          } else {
            cards[i].style.setProperty('--cb-spot-alpha', '0');
          }
        }
      },
      { passive: true }
    );
  }

  function magnetic(selector = '.cb-magnetic, [data-magnetic]', strength = 0.28) {
    if (typeof window === 'undefined' || window.matchMedia('(pointer: coarse)').matches) return;
    document.querySelectorAll(selector).forEach((el) => {
      if (el.dataset.cbMagBound) return;
      el.dataset.cbMagBound = '1';
      el.style.transition = 'transform 220ms cubic-bezier(0.22, 1, 0.36, 1)';
      el.addEventListener('pointermove', (e) => {
        const r = el.getBoundingClientRect();
        const dx = (e.clientX - (r.left + r.width * 0.5)) * strength;
        const dy = (e.clientY - (r.top + r.height * 0.5)) * strength;
        el.style.transform = `translate3d(${dx.toFixed(1)}px, ${dy.toFixed(1)}px, 0)`;
      });
      el.addEventListener('pointerleave', () => {
        el.style.transform = 'translate3d(0, 0, 0)';
      });
    });
  }

  function tilt(selector = '.cb-tilt, [data-tilt]', maxDeg = 6) {
    if (typeof window === 'undefined' || window.matchMedia('(pointer: coarse)').matches) return;
    document.querySelectorAll(selector).forEach((el) => {
      if (el.dataset.cbTiltBound) return;
      el.dataset.cbTiltBound = '1';
      el.style.transformStyle = 'preserve-3d';
      el.style.transition = 'transform 260ms cubic-bezier(0.22, 1, 0.36, 1)';
      el.addEventListener('pointermove', (e) => {
        const r = el.getBoundingClientRect();
        const nx = (e.clientX - r.left) / Math.max(r.width, 1) - 0.5;
        const ny = (e.clientY - r.top) / Math.max(r.height, 1) - 0.5;
        const rx = (-ny * maxDeg * 2).toFixed(2);
        const ry = (nx * maxDeg * 2).toFixed(2);
        el.style.transform = `perspective(900px) rotateX(${rx}deg) rotateY(${ry}deg) scale3d(1.01, 1.01, 1.01)`;
      });
      el.addEventListener('pointerleave', () => {
        el.style.transform = 'perspective(900px) rotateX(0deg) rotateY(0deg) scale3d(1, 1, 1)';
      });
    });
  }

  /* ------------------------------------------------------------------------
   * 4. PROGRESSIVE REVEAL, PARALLAX, COUNTERS & MARQUEE
   * ------------------------------------------------------------------------ */
  function reveal(selector = '[data-reveal], .cb-reveal', opts = {}) {
    injectBaseStyles();
    const els = Array.from(document.querySelectorAll(selector));
    if (!els.length) return;

    // Never hide elements during automated headless QA audits
    if (global.__BC_QA_AUDIT) {
      els.forEach((el) => el.classList.add('cb-in'));
      return;
    }

    const vh = window.innerHeight || 800;
    els.forEach((el, idx) => {
      const delay = el.dataset.revealDelay || (opts.stagger ? (idx % 6) * opts.stagger : 0);
      if (delay) el.style.setProperty('--cb-reveal-delay', Number(delay) + 'ms');
      if (el.dataset.revealY) el.style.setProperty('--cb-reveal-y', el.dataset.revealY + 'px');
      el.setAttribute('data-cb-reveal-ready', '1');
      const r = el.getBoundingClientRect();
      if (r.top < vh * 0.94) {
        requestAnimationFrame(() => el.classList.add('cb-in'));
      }
    });

    if (typeof IntersectionObserver !== 'undefined') {
      const io = new IntersectionObserver(
        (entries) => {
          entries.forEach((en) => {
            if (en.isIntersecting) {
              en.target.classList.add('cb-in');
              io.unobserve(en.target);
            }
          });
        },
        { threshold: 0.08, rootMargin: '0px 0px -24px 0px' }
      );
      els.forEach((el) => {
        if (!el.classList.contains('cb-in')) io.observe(el);
      });
    } else {
      els.forEach((el) => el.classList.add('cb-in'));
    }
  }

  function parallax(selector = '[data-parallax]') {
    if (typeof window === 'undefined' || window.matchMedia('(max-width: 768px)').matches) return;
    bindGlobalTrackers();
    document.querySelectorAll(selector).forEach((el) => {
      if (el.dataset.cbPxBound) return;
      el.dataset.cbPxBound = '1';
      const speed = parseFloat(el.dataset.parallax || '0.12') || 0.12;
      STATE.parallaxItems.push({ el, speed });
    });
  }

  function countUp(selector = '[data-count]') {
    const els = Array.from(document.querySelectorAll(selector));
    if (!els.length) return;

    const runCounter = (el) => {
      if (el.dataset.cbCounted) return;
      el.dataset.cbCounted = '1';
      const target = parseFloat(el.dataset.count || '0');
      if (Number.isNaN(target)) return;
      const decimals = el.dataset.decimals !== undefined
        ? parseInt(el.dataset.decimals, 10)
        : ((String(el.dataset.count).split('.')[1] || '').length);
      const prefix = el.dataset.prefix || '';
      const suffix = el.dataset.suffix || '';
      const dur = parseInt(el.dataset.duration || '1200', 10);
      const t0 = performance.now();

      const tick = (now) => {
        const p = Math.min(1, (now - t0) / dur);
        const eased = p === 1 ? 1 : 1 - Math.pow(2, -10 * p);
        const cur = (target * eased).toLocaleString('en-US', {
          minimumFractionDigits: decimals,
          maximumFractionDigits: decimals,
        });
        el.textContent = prefix + cur + suffix;
        if (p < 1) requestAnimationFrame(tick);
      };
      requestAnimationFrame(tick);
    };

    if (typeof IntersectionObserver !== 'undefined') {
      const io = new IntersectionObserver(
        (entries) => {
          entries.forEach((en) => {
            if (en.isIntersecting) {
              runCounter(en.target);
              io.unobserve(en.target);
            }
          });
        },
        { threshold: 0.2 }
      );
      els.forEach((el) => io.observe(el));
    } else {
      els.forEach(runCounter);
    }
  }

  function marquee(selector = '[data-marquee]', defaultDurSec = 26) {
    injectBaseStyles();
    document.querySelectorAll(selector).forEach((wrap) => {
      if (wrap.dataset.cbMarqueeBound) return;
      wrap.dataset.cbMarqueeBound = '1';
      wrap.classList.add('cb-marquee-wrap');
      const dur = parseFloat(wrap.dataset.marqueeDuration || String(defaultDurSec)) || defaultDurSec;
      wrap.style.setProperty('--cb-marquee-dur', dur + 's');
      let track = wrap.querySelector('.cb-marquee-track');
      if (!track) {
        track = document.createElement('div');
        track.className = 'cb-marquee-track';
        while (wrap.firstChild) track.appendChild(wrap.firstChild);
        wrap.appendChild(track);
      }
      const clone = track.cloneNode(true);
      clone.setAttribute('aria-hidden', 'true');
      wrap.appendChild(clone);
    });
  }

  /* ------------------------------------------------------------------------
   * 5. INTERACTIVE TABS, ACCORDIONS, FILM GRAIN & LIVE CMD+K COMMAND PALETTE
   * ------------------------------------------------------------------------ */
  function tabs(selector = '[data-tabs]') {
    document.querySelectorAll(selector).forEach((root) => {
      if (root.dataset.cbTabsBound) return;
      root.dataset.cbTabsBound = '1';
      const triggers = Array.from(root.querySelectorAll('[data-tab-target]'));
      const panels = Array.from(root.querySelectorAll('[data-tab-panel]'));
      if (!triggers.length || !panels.length) return;

      const activate = (key) => {
        triggers.forEach((btn) => {
          const on = btn.dataset.tabTarget === key;
          btn.classList.toggle('is-active', on);
          btn.setAttribute('aria-selected', on ? 'true' : 'false');
        });
        panels.forEach((p) => {
          const on = p.dataset.tabPanel === key;
          p.hidden = !on;
          p.classList.toggle('is-active', on);
        });
      };

      triggers.forEach((btn) => {
        btn.addEventListener('click', () => activate(btn.dataset.tabTarget));
      });
      const initial = triggers.find((b) => b.classList.contains('is-active')) || triggers[0];
      if (initial) activate(initial.dataset.tabTarget);
    });
  }

  function accordion(selector = '[data-accordion]') {
    document.querySelectorAll(selector).forEach((root) => {
      if (root.dataset.cbAccBound) return;
      root.dataset.cbAccBound = '1';
      const items = Array.from(root.querySelectorAll('[data-acc-item]'));
      items.forEach((item) => {
        const btn = item.querySelector('[data-acc-trigger]') || item.querySelector('button');
        const body = item.querySelector('[data-acc-body]');
        if (!btn || !body) return;
        const sync = (open) => {
          item.classList.toggle('is-open', open);
          btn.setAttribute('aria-expanded', open ? 'true' : 'false');
          body.hidden = !open;
        };
        sync(item.classList.contains('is-open'));
        btn.addEventListener('click', () => {
          const next = !item.classList.contains('is-open');
          if (root.dataset.accordion === 'single') {
            items.forEach((other) => {
              if (other !== item) {
                other.classList.remove('is-open');
                const ob = other.querySelector('[data-acc-body]');
                if (ob) ob.hidden = true;
              }
            });
          }
          sync(next);
        });
      });
    });
  }

  function grain(opacity = 0.032) {
    if (typeof document === 'undefined' || document.getElementById('cb-film-grain') || opacity <= 0) return;
    const c = document.createElement('canvas');
    c.width = 128;
    c.height = 128;
    const ctx = c.getContext('2d');
    if (!ctx) return;
    const img = ctx.createImageData(128, 128);
    let seed = 1337;
    for (let i = 0; i < img.data.length; i += 4) {
      seed = (seed * 1664525 + 1013904223) >>> 0;
      const v = (seed >>> 24) & 255;
      img.data[i] = v;
      img.data[i + 1] = v;
      img.data[i + 2] = v;
      img.data[i + 3] = 255;
    }
    ctx.putImageData(img, 0, 0);
    const div = document.createElement('div');
    div.id = 'cb-film-grain';
    div.setAttribute('aria-hidden', 'true');
    div.style.cssText =
      `position:fixed;inset:0;pointer-events:none;z-index:9998;opacity:${opacity};` +
      `background-image:url(${c.toDataURL()});background-repeat:repeat;mix-blend-mode:overlay;`;
    document.body.appendChild(div);
  }

  function commandPalette(items = [], opts = {}) {
    if (typeof document === 'undefined') return null;
    injectBaseStyles();
    let backdrop = document.querySelector('.cb-cmdk-backdrop');
    if (backdrop) backdrop.remove();

    backdrop = document.createElement('div');
    backdrop.className = 'cb-cmdk-backdrop';
    backdrop.innerHTML = `
      <div class="cb-cmdk-dialog" role="dialog" aria-modal="true" aria-label="Command Menu">
        <div class="cb-cmdk-input-row">
          <span style="opacity:.55">⌘</span>
          <input type="text" class="cb-cmdk-input" placeholder="${opts.placeholder || 'Type a command or jump to section…'}" />
          <span class="cb-cmdk-kbd">ESC</span>
        </div>
        <div class="cb-cmdk-list"></div>
      </div>
    `;
    document.body.appendChild(backdrop);

    const input = backdrop.querySelector('.cb-cmdk-input');
    const list = backdrop.querySelector('.cb-cmdk-list');
    let activeIdx = 0;
    let filtered = items.slice();

    const close = () => backdrop.classList.remove('cb-open');
    const open = () => {
      backdrop.classList.add('cb-open');
      input.value = '';
      renderList('');
      setTimeout(() => input.focus(), 10);
    };
    const toggle = () => (backdrop.classList.contains('cb-open') ? close() : open());

    const runItem = (it) => {
      close();
      if (!it) return;
      if (typeof it.action === 'function') it.action();
      else if (it.href) {
        const el = it.href.startsWith('#') ? document.querySelector(it.href) : null;
        if (el) el.scrollIntoView({ behavior: 'smooth' });
        else window.location.href = it.href;
      }
    };

    const renderList = (q) => {
      const needle = (q || '').trim().toLowerCase();
      filtered = items.filter(
        (it) => !needle || (it.label + ' ' + (it.hint || '')).toLowerCase().includes(needle)
      );
      activeIdx = 0;
      list.innerHTML = '';
      filtered.forEach((it, i) => {
        const btn = document.createElement('button');
        btn.type = 'button';
        btn.className = 'cb-cmdk-item' + (i === activeIdx ? ' cb-active' : '');
        btn.innerHTML =
          `<span>${it.label}</span>` +
          (it.shortcut ? `<span class="cb-cmdk-kbd">${it.shortcut}</span>` : `<span class="cb-cmdk-sub">${it.hint || 'Jump ↵'}</span>`);
        btn.addEventListener('click', () => runItem(it));
        list.appendChild(btn);
      });
    };

    input.addEventListener('input', () => renderList(input.value));
    input.addEventListener('keydown', (e) => {
      const rows = list.querySelectorAll('.cb-cmdk-item');
      if (e.key === 'ArrowDown') {
        e.preventDefault();
        activeIdx = Math.min(filtered.length - 1, activeIdx + 1);
        rows.forEach((r, i) => r.classList.toggle('cb-active', i === activeIdx));
      } else if (e.key === 'ArrowUp') {
        e.preventDefault();
        activeIdx = Math.max(0, activeIdx - 1);
        rows.forEach((r, i) => r.classList.toggle('cb-active', i === activeIdx));
      } else if (e.key === 'Enter' && filtered[activeIdx]) {
        e.preventDefault();
        runItem(filtered[activeIdx]);
      } else if (e.key === 'Escape') {
        close();
      }
    });

    backdrop.addEventListener('click', (e) => {
      if (e.target === backdrop) close();
    });

    window.addEventListener('keydown', (e) => {
      if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === 'k') {
        e.preventDefault();
        toggle();
      } else if (e.key === 'Escape' && backdrop.classList.contains('cb-open')) {
        close();
      }
    });

    document.querySelectorAll('[data-cmdk-trigger]').forEach((btn) => {
      btn.addEventListener('click', (e) => {
        e.preventDefault();
        open();
      });
    });

    renderList('');
    return { open, close, toggle };
  }

  function boot(opts = {}) {
    bindGlobalTrackers();
    if (opts.shader && opts.shader.target) {
      shader(opts.shader.target, opts.shader.preset || 'liquid-aurora', opts.shader);
    }
    if (opts.spotlight !== false) spotlight(typeof opts.spotlight === 'string' ? opts.spotlight : undefined, opts.spotlightOpts);
    if (opts.magnetic !== false) magnetic();
    if (opts.tilt !== false) tilt();
    if (opts.reveal !== false) reveal(undefined, { stagger: opts.stagger ?? 55 });
    if (opts.parallax !== false) parallax();
    if (opts.countUp !== false) countUp();
    if (opts.marquee !== false) marquee();
    if (opts.tabs !== false) tabs();
    if (opts.accordion !== false) accordion();
    if (opts.grain !== undefined && opts.grain !== false) grain(typeof opts.grain === 'number' ? opts.grain : 0.03);
    if (Array.isArray(opts.commands) && opts.commands.length) commandPalette(opts.commands, opts.commandOpts);
    if (global.lucide && typeof global.lucide.createIcons === 'function') {
      global.lucide.createIcons();
    }
  }

  function setTime(tSec) {
    for (let i = 0; i < STATE.shaders.length; i++) {
      if (STATE.shaders[i] && typeof STATE.shaders[i].renderAt === 'function') {
        STATE.shaders[i].renderAt(tSec);
      }
    }
  }

  global.Carbon = {
    shader,
    setTime,
    spotlight,
    magnetic,
    tilt,
    reveal,
    parallax,
    countUp,
    marquee,
    tabs,
    accordion,
    grain,
    commandPalette,
    boot,
    presets: Object.keys(SHADER_PRESETS),
  };
})(typeof window !== 'undefined' ? window : this);
