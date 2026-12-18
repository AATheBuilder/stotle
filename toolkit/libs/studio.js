/* Stotle Studio: complete posters, carousels, reels and logos from a short spec.
   The spec says WHAT (layout, theme, words, photo); Studio decides HOW: grid, type sizes,
   text fitting (never splits a word, never spills out), colour, grain and motion.

   Studio.render(spec)        -> builds the page for spec.kind: post | carousel | reel | logo
   Studio.logoSVG(spec)       -> standalone SVG string of a logo
   window.__studioReady       -> true once fonts are loaded and all text is fitted
   window.__studioIssues      -> list of warnings (text shrunk a lot, picture missing, ...)
   window.__studioFrame(t)    -> (reels) draw the frame at t seconds; window.__studioDuration
*/
(function () {
  "use strict";

  // ------------------------------------------------------------------ themes
  const THEMES = {
    midnight: { bg: "#07080d", bg2: "#151a33", ink: "#f4f5fa", accent: "#8d96ff", accent2: "#53e0c9", dark: true,
      display: "'Space Grotesk'", dw: 600, dls: "-0.035em", body: "'Inter'", mono: "'JetBrains Mono'", bgStyle: "mesh" },
    paper: { bg: "#f3ede2", bg2: "#e6dccb", ink: "#1d1915", accent: "#b6421e", accent2: "#2e5c4f", dark: false,
      display: "'Fraunces'", dw: 600, dls: "-0.025em", body: "'Manrope'", mono: "'IBM Plex Mono'", bgStyle: "paper", italicEm: true },
    swiss: { bg: "#f0eee8", bg2: "#e4e1d8", ink: "#111111", accent: "#ff4a00", accent2: "#111111", dark: false,
      display: "'Inter'", dw: 800, dls: "-0.055em", body: "'Inter'", mono: "'JetBrains Mono'", bgStyle: "grid" },
    noir: { bg: "#0d0c0b", bg2: "#221d17", ink: "#f2ece2", accent: "#d6b47c", accent2: "#8c6a3f", dark: true,
      display: "'Playfair Display'", dw: 500, dls: "-0.015em", body: "'Manrope'", mono: "'IBM Plex Mono'", bgStyle: "vignette", italicEm: true },
    pop: { bg: "#ffe8d2", bg2: "#ffc9a8", ink: "#1e1933", accent: "#ff4b2b", accent2: "#3b56ff", dark: false,
      display: "'Syne'", dw: 800, dls: "-0.035em", body: "'Manrope'", mono: "'JetBrains Mono'", bgStyle: "blobs" },
    velvet: { bg: "#130a1c", bg2: "#2c1238", ink: "#f8ecdd", accent: "#f3b25a", accent2: "#e45f80", dark: true,
      display: "'DM Serif Display'", dw: 400, dls: "-0.01em", body: "'Manrope'", mono: "'IBM Plex Mono'", bgStyle: "mesh", italicEm: true },
    forest: { bg: "#0f1d16", bg2: "#1d3a2b", ink: "#eef3e6", accent: "#b9e36c", accent2: "#e9c46a", dark: true,
      display: "'Fraunces'", dw: 600, dls: "-0.025em", body: "'Manrope'", mono: "'IBM Plex Mono'", bgStyle: "mesh", italicEm: true },
    arctic: { bg: "#edf3f8", bg2: "#d5e4f0", ink: "#0d2133", accent: "#2563eb", accent2: "#0ea5a4", dark: false,
      display: "'Manrope'", dw: 800, dls: "-0.04em", body: "'Manrope'", mono: "'JetBrains Mono'", bgStyle: "mesh" },
    bold: { bg: "#0a0a0a", bg2: "#1c1c1c", ink: "#fafafa", accent: "#e6ff3a", accent2: "#ff3ea5", dark: true,
      display: "'Bebas Neue'", dw: 400, dls: "0.005em", body: "'Inter'", mono: "'JetBrains Mono'", bgStyle: "grain", upper: true, lh: 0.9 },
    sunset: { bg: "#2a1023", bg2: "#7a2a3a", ink: "#fff1e6", accent: "#ffb547", accent2: "#ff6b6b", dark: true,
      display: "'Syne'", dw: 700, dls: "-0.03em", body: "'Manrope'", mono: "'JetBrains Mono'", bgStyle: "mesh" },
  };
  const issues = (window.__studioIssues = []);
  const note = (m) => { if (!issues.includes(m)) issues.push(m); };

  // ------------------------------------------------------------------ helpers
  const esc = (s) => String(s == null ? "" : s).replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
  // *word* -> accent emphasis; line breaks kept
  const rich = (s) => esc(s).replace(/\*([^*]+)\*/g, '<em class="em">$1</em>').replace(/\n/g, "<br>");
  const h = (tag, cls, html, style) => { const e = document.createElement(tag); if (cls) e.className = cls; if (html != null) e.innerHTML = html; if (style) e.style.cssText = style; return e; };
  const clamp = (v, a, b) => Math.max(a, Math.min(b, v));
  const lerp = (a, b, t) => a + (b - a) * t;
  const ease = { out: (t) => 1 - Math.pow(1 - clamp(t, 0, 1), 3), inOut: (t) => { t = clamp(t, 0, 1); return t < 0.5 ? 4 * t * t * t : 1 - Math.pow(-2 * t + 2, 3) / 2; },
    back: (t) => { t = clamp(t, 0, 1); const c = 1.4; return 1 + (c + 1) * Math.pow(t - 1, 3) + c * Math.pow(t - 1, 2); },
    spring: (t) => { t = Math.max(0, t); return t >= 1.6 ? 1 : 1 - Math.exp(-6 * t) * Math.cos(9 * t); } };
  const hash = (s) => { let x = 2166136261; for (const c of String(s)) { x ^= c.charCodeAt(0); x = Math.imul(x, 16777619); } return (x >>> 0); };
  const hexA = (hex, a) => { const m = hex.replace("#", ""); const n = parseInt(m.length === 3 ? m.split("").map((c) => c + c).join("") : m, 16);
    return `rgba(${(n >> 16) & 255},${(n >> 8) & 255},${n & 255},${a})`; };
  const imgSrc = (s) => { if (!s) return ""; s = String(s).trim(); if (/^(https?:|data:|file:)/.test(s)) return s; if (s.startsWith("/gen/")) return s.slice(1); return s; };

  const SIZES = { portrait: [1080, 1350], square: [1080, 1080], story: [1080, 1920], landscape: [1200, 630], wide: [1920, 1080],
    "9:16": [720, 1280], "16:9": [1280, 720], "1:1": [720, 720], "4:5": [1080, 1350] };
  function sizeOf(spec, def) {
    const s = spec.size || spec.format || def;
    if (SIZES[s]) return SIZES[s];
    const m = String(s).match(/(\d+)\s*[x×]\s*(\d+)/); return m ? [+m[1], +m[2]] : SIZES[def];
  }

  function theme(spec) {
    let base = THEMES[spec.theme] || THEMES[(spec.theme || "").toLowerCase()];
    if (!base) { if (spec.theme) note(`Unknown theme "${spec.theme}": used midnight. Themes: ${Object.keys(THEMES).join(", ")}`); base = THEMES.midnight; }
    const t = Object.assign({}, base);
    if (spec.accent) t.accent = spec.accent;
    if (spec.accent2) t.accent2 = spec.accent2;
    if (spec.colors) Object.assign(t, spec.colors);
    t.muted = hexA(t.ink, 0.66); t.faint = hexA(t.ink, 0.14); t.surface = hexA(t.ink, t.dark ? 0.07 : 0.06);
    return t;
  }

  // ------------------------------------------------------------------ base CSS (one stylesheet, themed by CSS variables)
  function css(T, W, H) {
    const U = Math.min(W, H) / 100;
    return `
    :root{--bg:${T.bg};--bg2:${T.bg2};--ink:${T.ink};--muted:${T.muted};--faint:${T.faint};--surface:${T.surface};--accent:${T.accent};--accent2:${T.accent2};
      --display:${T.display},sans-serif;--body:${T.body},sans-serif;--mono:${T.mono},monospace;--dw:${T.dw};--dls:${T.dls};--u:${U}px;--pad:${(7 * U).toFixed(1)}px;--onaccent:${lum(T.accent) > 0.55 ? "#111" : "#fff"}}
    html,body{margin:0;padding:0;background:var(--bg);}
    *{box-sizing:border-box}
    .stage{position:relative;width:${W}px;height:${H}px;overflow:hidden;background:var(--bg);color:var(--ink);font-family:var(--body);-webkit-font-smoothing:antialiased;text-rendering:geometricPrecision}
    .layer{position:absolute;inset:0}
    .pad{position:absolute;inset:var(--pad);display:flex;flex-direction:column}
    .display{font-family:var(--display);font-weight:var(--dw);letter-spacing:var(--dls);line-height:${T.lh || 1.02};${T.upper ? "text-transform:uppercase;" : ""}
      overflow-wrap:normal;word-break:normal;hyphens:manual;text-wrap:balance;margin:0}
    .display .em{font-style:${T.italicEm ? "italic" : "normal"};color:var(--accent)}
    .fitbox{min-height:0;overflow:hidden;display:flex;flex-direction:column}
    .fitbox.end{justify-content:flex-end}.fitbox.center{justify-content:center}
    .eyebrow{display:inline-flex;align-items:center;gap:calc(var(--u)*1.1);align-self:flex-start;font-family:var(--mono);font-size:calc(var(--u)*1.75);letter-spacing:.16em;text-transform:uppercase;
      padding:calc(var(--u)*1) calc(var(--u)*2);border:1px solid var(--faint);border-radius:99px;color:var(--ink);background:${hexA(T.bg, 0.25)};backdrop-filter:blur(6px);white-space:nowrap}
    .eyebrow i{width:calc(var(--u)*1);height:calc(var(--u)*1);border-radius:50%;background:var(--accent);display:block}
    .sub{font-size:calc(var(--u)*3.05);line-height:1.42;color:var(--muted);margin:0;max-width:34em;text-wrap:pretty}
    .brand{display:flex;align-items:center;gap:calc(var(--u)*1.4);font-family:var(--display);font-weight:${Math.max(600, T.dw)};font-size:calc(var(--u)*2.8);letter-spacing:-0.02em;${T.upper ? "text-transform:uppercase;letter-spacing:.02em;" : ""}}
    .brand .mk{width:calc(var(--u)*4.2);height:calc(var(--u)*4.2);flex:none}
    .meta{font-family:var(--mono);font-size:calc(var(--u)*1.7);letter-spacing:.16em;text-transform:uppercase;color:var(--muted);white-space:nowrap}
    .top{display:flex;justify-content:space-between;align-items:center;gap:calc(var(--u)*2)}
    .details{display:grid;grid-template-columns:repeat(auto-fit,minmax(0,1fr));gap:0;border-top:1px solid var(--faint);border-bottom:1px solid var(--faint)}
    .details>div{padding:calc(var(--u)*1.9) calc(var(--u)*1.6) calc(var(--u)*1.9) 0;min-width:0}
    .details>div+div{padding-left:calc(var(--u)*1.9);border-left:1px solid var(--faint)}
    .details b{display:block;font-family:var(--mono);font-weight:400;font-size:calc(var(--u)*1.5);letter-spacing:.16em;text-transform:uppercase;color:var(--muted);margin-bottom:calc(var(--u)*.6)}
    .details span{display:block;font-size:calc(var(--u)*2.55);font-weight:600;line-height:1.25}
    .row{display:flex;align-items:center;gap:calc(var(--u)*1.8);flex-wrap:wrap}
    .cta{display:inline-flex;align-items:center;gap:calc(var(--u)*1.2);background:var(--accent);color:var(--onaccent);font-weight:700;font-size:calc(var(--u)*2.45);
      padding:calc(var(--u)*1.7) calc(var(--u)*3);border-radius:99px;white-space:nowrap;box-shadow:0 calc(var(--u)*1) calc(var(--u)*3) ${hexA(T.accent, 0.35)}}
    .cta svg{width:1em;height:1em}
    .ghost{font-family:var(--mono);font-size:calc(var(--u)*2);color:var(--muted);letter-spacing:.04em;white-space:nowrap}
    .photo{position:absolute;inset:0;width:100%;height:100%;object-fit:cover}
    .scrim{position:absolute;inset:0}
    .grain{position:absolute;inset:-50%;width:200%;height:200%;pointer-events:none;opacity:${T.dark ? 0.12 : 0.16};mix-blend-mode:${T.dark ? "overlay" : "multiply"};
      background-image:url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='220' height='220'%3E%3Cfilter id='n'%3E%3CfeTurbulence type='fractalNoise' baseFrequency='.9' numOctaves='2' stitchTiles='stitch'/%3E%3CfeColorMatrix values='0 0 0 0 .5 0 0 0 0 .5 0 0 0 0 .5 0 0 0 .9 0'/%3E%3C/filter%3E%3Crect width='100%25' height='100%25' filter='url(%23n)'/%3E%3C/svg%3E")}
    .rule{height:1px;background:var(--faint)}
    .num{font-family:var(--display);font-weight:var(--dw);letter-spacing:var(--dls);font-variant-numeric:tabular-nums;line-height:.9}
    .list{display:flex;flex-direction:column;gap:0}
    .list .it{display:grid;grid-template-columns:calc(var(--u)*7) 1fr;gap:calc(var(--u)*1.5);padding:calc(var(--u)*2.2) 0;border-top:1px solid var(--faint);align-items:baseline}
    .list .it .n{font-family:var(--mono);font-size:calc(var(--u)*2);color:var(--accent);letter-spacing:.08em}
    .list .it h4{margin:0;font-family:var(--display);font-weight:var(--dw);letter-spacing:var(--dls);font-size:calc(var(--u)*3.6);line-height:1.12;${T.upper ? "text-transform:uppercase;" : ""}}
    .list .it p{margin:calc(var(--u)*.7) 0 0;color:var(--muted);font-size:calc(var(--u)*2.3);line-height:1.4}
    .chip{display:inline-flex;align-items:center;font-size:calc(var(--u)*2);padding:calc(var(--u)*1) calc(var(--u)*1.9);border-radius:99px;border:1px solid var(--faint);background:var(--surface);white-space:nowrap}
    .qmark{font-family:var(--display);color:var(--accent);line-height:.6;font-size:calc(var(--u)*22);height:calc(var(--u)*9)}
    .counter{font-family:var(--mono);font-size:calc(var(--u)*1.7);letter-spacing:.14em;color:var(--muted)}
    `;
  }
  function lum(hex) { const m = hex.replace("#", ""); const n = parseInt(m.length === 3 ? m.split("").map((c) => c + c).join("") : m, 16);
    const c = [(n >> 16) & 255, (n >> 8) & 255, n & 255].map((v) => { v /= 255; return v <= 0.03928 ? v / 12.92 : Math.pow((v + 0.055) / 1.055, 2.4); });
    return 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2]; }

  // ------------------------------------------------------------------ backgrounds
  function background(T, style, seed, W, H) {
    const L = h("div", "layer bgl");
    const r = (i) => (hash(seed + ":" + i) % 1000) / 1000;
    style = style || T.bgStyle;
    if (style === "mesh" || style === "blobs") {
      const blobs = [[T.accent, 0.55], [T.accent2, 0.4], [T.bg2, 0.9], [T.accent, 0.25]];
      L.innerHTML = blobs.map(([c, a], i) => {
        const s = (style === "blobs" ? 0.55 : 0.85) * Math.max(W, H);
        const x = r(i) * W - s / 2, y = r(i + 9) * H - s / 2;
        return `<div class="blob" data-i="${i}" style="position:absolute;left:${x}px;top:${y}px;width:${s}px;height:${s}px;border-radius:50%;
          background:radial-gradient(circle,${hexA(c, a)} 0%,${hexA(c, 0)} 68%);filter:blur(${style === "blobs" ? 10 : 40}px)"></div>`;
      }).join("");
    } else if (style === "grid") {
      const step = Math.round(Math.min(W, H) / 12);
      L.style.backgroundImage = `linear-gradient(${T.faint} 1px,transparent 1px),linear-gradient(90deg,${T.faint} 1px,transparent 1px)`;
      L.style.backgroundSize = `${step}px ${step}px`; L.style.backgroundPosition = `${step / 2}px ${step / 2}px`; L.style.opacity = 0.55;
    } else if (style === "vignette") {
      L.style.background = `radial-gradient(120% 90% at 50% 30%, ${T.bg2} 0%, ${T.bg} 70%)`;
    } else if (style === "paper") {
      L.style.background = `radial-gradient(140% 100% at 20% 0%, ${hexA(T.bg2, 0.9)} 0%, ${T.bg} 60%)`;
    }
    return L;
  }
  const grain = () => h("div", "grain");

  // ------------------------------------------------------------------ text fitting: biggest size that fits, never splitting words
  function fit(el, box, maxPx, minPx) {
    let lo = minPx, hi = maxPx, best = minPx;
    const ok = () => el.scrollWidth <= box.clientWidth + 1 && el.offsetHeight <= box.clientHeight + 1 && widestWord(el) <= box.clientWidth + 1;
    for (let i = 0; i < 16 && hi - lo > 0.5; i++) {
      const mid = (lo + hi) / 2; el.style.fontSize = mid + "px";
      if (ok()) { best = mid; lo = mid; } else hi = mid;
    }
    el.style.fontSize = best + "px";
    if (!ok()) note(`Text does not fit even at ${Math.round(minPx)}px: "${el.textContent.slice(0, 50)}…" Make it shorter.`);
    else if (best < maxPx * 0.45) note(`Headline shrunk to ${Math.round(best)}px to fit: a shorter one would look stronger ("${el.textContent.slice(0, 40)}…").`);
    return best;
  }
  function widestWord(el) {
    // longest unbreakable run measured in the element's current font
    const words = el.textContent.split(/\s+/).filter(Boolean);
    if (!words.length) return 0;
    const probe = h("span", null, null, "position:absolute;visibility:hidden;white-space:nowrap");
    probe.className = el.className; probe.style.fontSize = el.style.fontSize;
    el.parentNode.appendChild(probe);
    let w = 0; for (const word of words) { probe.textContent = word; w = Math.max(w, probe.offsetWidth); }
    probe.remove(); return w;
  }
  const FITS = [];
  function fitLater(el, box, maxU, minU) { FITS.push([el, box, maxU, minU]); }
  function runFits(U) { for (const [el, box, mx, mn] of FITS.splice(0)) fit(el, box, mx * U, mn * U); }

  // ------------------------------------------------------------------ marks (logo symbols) in a 100x100 box
  const MARKS = ["chevron", "orbit", "stack", "grid", "petals", "spark", "wave", "hex", "monogram", "arch"];
  function markSVG(kind, name, c1, c2, opts = {}) {
    const a = opts.animate;
    const L = (name || "S").trim()[0].toUpperCase();
    const anim = (css) => (a ? `<style>${css}</style>` : "");
    switch (kind) {
      case "chevron": return `<svg viewBox="0 0 100 100" xmlns="http://www.w3.org/2000/svg">${anim(`.c{animation:cv 2.4s cubic-bezier(.6,0,.2,1) infinite}.c2{animation-delay:.18s}.c3{animation-delay:.36s}@keyframes cv{0%,100%{transform:translateY(0);opacity:1}40%{transform:translateY(-7px);opacity:.55}}`)}
        <g fill="none" stroke-linecap="round" stroke-linejoin="round" stroke-width="11"><path class="c c3" d="M22 82 50 58 78 82" stroke="${hexA(c1, 0.35)}"/><path class="c c2" d="M22 60 50 36 78 60" stroke="${hexA(c1, 0.65)}"/><path class="c" d="M22 38 50 14 78 38" stroke="${c2}"/></g></svg>`;
      case "orbit": return `<svg viewBox="0 0 100 100" xmlns="http://www.w3.org/2000/svg">${anim(`.o{transform-origin:50px 50px;animation:ob 3.2s linear infinite}@keyframes ob{to{transform:rotate(360deg)}}`)}
        <circle cx="50" cy="50" r="30" fill="none" stroke="${c1}" stroke-width="10"/><g class="o"><circle cx="50" cy="12" r="9" fill="${c2}"/></g></svg>`;
      case "stack": return `<svg viewBox="0 0 100 100" xmlns="http://www.w3.org/2000/svg">${anim(`.s{animation:st 2.6s ease-in-out infinite}.s2{animation-delay:.2s}.s3{animation-delay:.4s}@keyframes st{0%,100%{transform:translateX(0)}50%{transform:translateX(8px)}}`)}
        <rect class="s s3" x="14" y="62" width="58" height="16" rx="8" fill="${hexA(c1, 0.45)}"/><rect class="s s2" x="22" y="42" width="58" height="16" rx="8" fill="${hexA(c1, 0.75)}"/><rect class="s" x="30" y="22" width="58" height="16" rx="8" fill="${c2}"/></svg>`;
      case "grid": return `<svg viewBox="0 0 100 100" xmlns="http://www.w3.org/2000/svg">${anim(`.g{transform-origin:72px 72px;animation:gr 3s cubic-bezier(.7,0,.2,1) infinite}@keyframes gr{0%,30%{transform:rotate(0)}60%,100%{transform:rotate(90deg)}}`)}
        <rect x="12" y="12" width="34" height="34" rx="9" fill="${c1}"/><rect x="54" y="12" width="34" height="34" rx="17" fill="${hexA(c1, 0.55)}"/><rect x="12" y="54" width="34" height="34" rx="17" fill="${hexA(c1, 0.55)}"/><rect class="g" x="55" y="55" width="34" height="34" rx="4" fill="${c2}"/></svg>`;
      case "petals": return `<svg viewBox="0 0 100 100" xmlns="http://www.w3.org/2000/svg">${anim(`.p{transform-origin:50px 50px;animation:pt 4s cubic-bezier(.7,0,.2,1) infinite}@keyframes pt{0%,20%{transform:rotate(0)}50%,100%{transform:rotate(90deg)}}`)}
        <g class="p"><path d="M50 50V12a38 38 0 0 1 38 38z" fill="${c2}"/><path d="M50 50h38a38 38 0 0 1-38 38z" fill="${hexA(c1, 0.8)}"/><path d="M50 50v38a38 38 0 0 1-38-38z" fill="${hexA(c1, 0.55)}"/><path d="M50 50H12a38 38 0 0 1 38-38z" fill="${hexA(c1, 0.3)}"/></g></svg>`;
      case "spark": return `<svg viewBox="0 0 100 100" xmlns="http://www.w3.org/2000/svg">${anim(`.k{transform-origin:50px 50px;animation:sk 2.8s ease-in-out infinite}@keyframes sk{0%,100%{transform:scale(1) rotate(0)}50%{transform:scale(.82) rotate(45deg)}}`)}
        <g class="k"><path d="M50 6C53 36 64 47 94 50 64 53 53 64 50 94 47 64 36 53 6 50 36 47 47 36 50 6Z" fill="${c2}"/></g><circle cx="80" cy="20" r="6" fill="${hexA(c1, 0.6)}"/></svg>`;
      case "wave": return `<svg viewBox="0 0 100 100" xmlns="http://www.w3.org/2000/svg">${anim(`.w{stroke-dasharray:22 10;animation:wv 1.6s linear infinite}@keyframes wv{to{stroke-dashoffset:-64}}`)}
        <g fill="none" stroke-width="9" stroke-linecap="round"><path class="w" d="M12 34c10-10 19-10 29 0s19 10 29 0 13-8 18-6" stroke="${c2}"/><path d="M12 54c10-10 19-10 29 0s19 10 29 0 13-8 18-6" stroke="${hexA(c1, 0.7)}"/><path d="M12 74c10-10 19-10 29 0s19 10 29 0 13-8 18-6" stroke="${hexA(c1, 0.4)}"/></g></svg>`;
      case "hex": return `<svg viewBox="0 0 100 100" xmlns="http://www.w3.org/2000/svg">${anim(`.x{transform-origin:50px 50px;animation:hx 3.6s cubic-bezier(.7,0,.2,1) infinite}@keyframes hx{0%,25%{transform:rotate(0)}55%,100%{transform:rotate(60deg)}}`)}
        <path d="M50 8 86 29v42L50 92 14 71V29z" fill="${c1}"/><g class="x"><path d="M50 32 66 41v18L50 68 34 59V41z" fill="${c2}"/></g></svg>`;
      case "arch": return `<svg viewBox="0 0 100 100" xmlns="http://www.w3.org/2000/svg">${anim(`.r{animation:ar 2.8s ease-in-out infinite}@keyframes ar{0%,100%{transform:translateY(0)}50%{transform:translateY(-5px)}}`)}
        <path d="M14 90V50a36 36 0 0 1 72 0v40H66V50a16 16 0 0 0-32 0v40z" fill="${c1}"/><circle class="r" cx="50" cy="20" r="9" fill="${c2}"/></svg>`;
      default: // monogram
        return `<svg viewBox="0 0 100 100" xmlns="http://www.w3.org/2000/svg">${anim(`.m{stroke-dasharray:250;animation:mg 3s ease-in-out infinite}@keyframes mg{0%{stroke-dashoffset:250}45%,80%{stroke-dashoffset:0}100%{stroke-dashoffset:-250}}`)}
          <rect x="6" y="6" width="88" height="88" rx="26" fill="${c1}"/><rect class="m" x="13" y="13" width="74" height="74" rx="20" fill="none" stroke="${c2}" stroke-width="3"/>
          <text x="50" y="52" text-anchor="middle" dominant-baseline="central" font-family="${opts.font || "Inter"},sans-serif" font-weight="800" font-size="52" fill="${opts.letterColor || "#fff"}">${esc(L)}</text></svg>`;
    }
  }
  function brandEl(spec, T) {
    const b = spec.brand || {};
    const name = typeof b === "string" ? b : b.name;
    if (!name) return h("div");
    const mark = (typeof b === "object" && b.mark) || "none";
    const e = h("div", "brand");
    if (mark !== "none") e.appendChild(h("div", "mk", markSVG(mark, name, T.ink, T.accent, { font: T.display.replace(/'/g, ""), letterColor: T.bg })));
    e.appendChild(h("span", null, esc(name)));
    return e;
  }

  // ------------------------------------------------------------------ post layouts
  function topRow(spec, T) {
    const r = h("div", "top"); r.appendChild(brandEl(spec, T));
    if (spec.tag) r.appendChild(h("div", "meta", esc(spec.tag)));
    return r;
  }
  function eyebrow(text) { return text ? h("div", "eyebrow", `<i></i>${esc(text)}`) : null; }
  function detailsEl(d) {
    if (!d || !d.length) return null;
    const e = h("div", "details");
    d.slice(0, 4).forEach((x) => {
      let k = "", v = "";
      if (typeof x === "string") { const m = x.match(/^([^:]{1,14}):\s*(.+)$/); if (m) { k = m[1]; v = m[2]; } else v = x; }
      else { k = x.label || x.k || ""; v = x.value || x.v || ""; }
      e.appendChild(h("div", null, (k ? `<b>${esc(k)}</b>` : "") + `<span>${esc(v)}</span>`));
    });
    return e;
  }
  const ARROW = `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"><path d="M7 17 17 7M8 7h9v9"/></svg>`;
  function ctaRow(spec) {
    if (!spec.cta && !spec.url) return null;
    const r = h("div", "row");
    if (spec.cta) r.appendChild(h("div", "cta", esc(spec.cta) + ARROW));
    if (spec.url) r.appendChild(h("div", "ghost", esc(spec.url)));
    return r;
  }
  function photoEl(src, pos) {
    const i = h("img", "photo"); i.src = imgSrc(src); if (pos) i.style.objectPosition = pos;
    i.onerror = () => note(`Picture not found: ${src}`);
    return i;
  }
  const gap = (u) => h("div", null, null, `height:calc(var(--u)*${u});flex:none`);
  const add = (p, ...els) => els.forEach((e) => e && p.appendChild(e));

  function headline(spec, cls = "") {
    const box = h("div", "fitbox " + cls); box.style.flex = "1 1 auto";
    const t = h("h1", "display", rich(spec.title || spec.headline || ""));
    box.appendChild(t); return [box, t];
  }

  const LAYOUTS = {
    hero(spec, T, S, W, H) {           // full-bleed photo (or rich background) with the words at the bottom
      if (spec.photo) {
        S.appendChild(photoEl(spec.photo, spec.photoPosition));
        S.appendChild(h("div", "scrim", null, `background:linear-gradient(180deg,${hexA(T.bg, 0.55)} 0%,${hexA(T.bg, 0)} 22%,${hexA(T.bg, 0)} 38%,${hexA(T.bg, 0.82)} 66%,${hexA(T.bg, 0.96)} 100%)`));
      }
      const P = h("div", "pad"); S.appendChild(P);
      add(P, topRow(spec, T));
      const [box, t] = headline(spec, "end");
      add(P, h("div", null, null, "flex:1 1 0"), eyebrow(spec.eyebrow), gap(2.4));
      box.style.flex = "0 1 auto"; box.style.maxHeight = (spec.photo ? 0.36 : 0.5) * H + "px"; box.style.height = (spec.photo ? 0.36 : 0.5) * H + "px";
      add(P, box, gap(2.2));
      if (spec.text) add(P, h("p", "sub", rich(spec.text)), gap(3));
      add(P, detailsEl(spec.details)); if (spec.details) add(P, gap(3));
      add(P, ctaRow(spec));
      fitLater(t, box, W > H ? 9 : 12.5, 4.2);
    },
    type(spec, T, S, W, H) {           // typographic poster: the headline is the picture
      const P = h("div", "pad"); S.appendChild(P);
      add(P, topRow(spec, T), gap(4), eyebrow(spec.eyebrow), gap(2.5));
      const [box, t] = headline(spec, "center"); add(P, box, gap(3));
      if (spec.text) add(P, h("p", "sub", rich(spec.text)), gap(3));
      add(P, detailsEl(spec.details)); if (spec.details) add(P, gap(3));
      add(P, ctaRow(spec));
      fitLater(t, box, W > H ? 13 : 19, 4.5);
    },
    split(spec, T, S, W, H) {          // photo panel + text panel
      const wide = W > H * 1.15;
      const ph = h("div", null, null, wide ? `position:absolute;right:0;top:0;bottom:0;width:48%;overflow:hidden` : `position:absolute;left:0;right:0;top:0;height:50%;overflow:hidden`);
      if (spec.photo) ph.appendChild(photoEl(spec.photo, spec.photoPosition)); else ph.style.background = `linear-gradient(135deg,${T.accent},${T.accent2})`;
      S.appendChild(ph);
      const P = h("div", "pad", null, wide ? "right:calc(48% + var(--pad))" : "top:calc(50% + var(--pad)*.8)"); S.appendChild(P);
      if (!wide) { const tr = topRow(spec, T); tr.style.cssText = "position:absolute;left:var(--pad);right:var(--pad);top:var(--pad);color:#fff;text-shadow:0 1px 12px rgba(0,0,0,.35)"; S.appendChild(tr); }
      else add(P, topRow(spec, T), gap(3));
      add(P, eyebrow(spec.eyebrow), gap(2));
      const [box, t] = headline(spec, wide ? "center" : ""); add(P, box, gap(2));
      if (spec.text) add(P, h("p", "sub", rich(spec.text)), gap(2.4));
      add(P, detailsEl(spec.details)); if (spec.details) add(P, gap(2.4));
      add(P, ctaRow(spec));
      fitLater(t, box, wide ? 8 : 9.5, 3.8);
    },
    event(spec, T, S, W, H) {          // date-led event poster
      const hasPhoto = !!spec.photo;
      if (hasPhoto) {
        S.appendChild(photoEl(spec.photo, spec.photoPosition));
        S.appendChild(h("div", "scrim", null, `background:linear-gradient(180deg,${hexA(T.bg, 0.6)} 0%,${hexA(T.bg, 0.05)} 25%,${hexA(T.bg, 0.25)} 45%,${hexA(T.bg, 0.9)} 70%,${T.bg} 100%)`));
      }
      const P = h("div", "pad"); S.appendChild(P);
      add(P, topRow(spec, T));
      add(P, h("div", null, null, "flex:1 1 0"));
      const d = spec.date || {};
      const day = d.day || "", month = d.month || "", weekday = d.weekday || "";
      if (day || month) {
        const dr = h("div", "row", null, "align-items:flex-end;gap:calc(var(--u)*2.4)");
        dr.appendChild(h("div", "num", esc(day), `font-size:calc(var(--u)*${hasPhoto ? 15 : 20});color:var(--accent)`));
        dr.appendChild(h("div", null, `<div class="meta" style="color:var(--ink)">${esc(weekday)}</div><div class="display" style="font-size:calc(var(--u)*5.2);text-wrap:nowrap">${esc(month)}</div>`, "padding-bottom:calc(var(--u)*1.2)"));
        add(P, dr, gap(2));
      }
      add(P, eyebrow(spec.eyebrow), gap(2));
      const [box, t] = headline(spec, "end"); box.style.flex = "0 1 auto"; box.style.height = (hasPhoto ? 0.2 : 0.26) * H + "px";
      add(P, box, gap(2.2));
      if (spec.text) add(P, h("p", "sub", rich(spec.text)), gap(2.6));
      add(P, detailsEl(spec.details)); if (spec.details) add(P, gap(3));
      add(P, ctaRow(spec));
      fitLater(t, box, 10.5, 4);
    },
    stat(spec, T, S, W, H) {           // one big number
      const P = h("div", "pad"); S.appendChild(P);
      add(P, topRow(spec, T), h("div", null, null, "flex:1 1 0"), eyebrow(spec.eyebrow), gap(2));
      const box = h("div", "fitbox end", null, `height:${0.3 * H}px;flex:none`);
      const n = h("div", "num", esc(spec.value || spec.stat || "")); n.style.color = "var(--accent)"; box.appendChild(n); add(P, box, gap(2));
      const [hb, t] = headline(spec); hb.style.flex = "0 1 auto"; hb.style.height = 0.16 * H + "px"; add(P, hb, gap(2));
      if (spec.text) add(P, h("p", "sub", rich(spec.text)), gap(2));
      add(P, h("div", null, null, "flex:1 1 0"));
      if (spec.source) add(P, h("div", "rule"), gap(1.6), h("div", "meta", esc(spec.source)));
      add(P, ctaRow(spec));
      fitLater(n, box, 34, 9); fitLater(t, hb, 6.5, 3);
    },
    quote(spec, T, S, W, H) {
      const P = h("div", "pad"); S.appendChild(P);
      add(P, topRow(spec, T), gap(5), h("div", "qmark", "“"));
      const [box, t] = headline({ title: spec.quote || spec.title }, "center"); add(P, box, gap(3));
      const who = h("div", "row");
      if (spec.photo) { const im = h("img", null, null, "width:calc(var(--u)*9);height:calc(var(--u)*9);border-radius:50%;object-fit:cover"); im.src = imgSrc(spec.photo); who.appendChild(im); }
      who.appendChild(h("div", null, `<div style="font-weight:700;font-size:calc(var(--u)*2.8)">${esc(spec.author || "")}</div><div class="meta">${esc(spec.role || "")}</div>`));
      add(P, h("div", "rule"), gap(2.5), who);
      fitLater(t, box, 8.5, 3.6);
    },
    list(spec, T, S, W, H) {
      const P = h("div", "pad"); S.appendChild(P);
      add(P, topRow(spec, T), gap(4), eyebrow(spec.eyebrow), gap(2));
      const [box, t] = headline(spec); box.style.flex = "0 0 auto"; box.style.height = 0.2 * H + "px"; add(P, box, gap(2));
      const L = h("div", "list"); (spec.items || []).slice(0, 6).forEach((it, i) => {
        const o = typeof it === "string" ? { title: it } : it;
        L.appendChild(h("div", "it", `<div class="n">${String(i + 1).padStart(2, "0")}</div><div><h4>${rich(o.title || "")}</h4>${o.text ? `<p>${esc(o.text)}</p>` : ""}</div>`));
      });
      const lb = h("div", "fitbox", null, "flex:1 1 auto"); lb.appendChild(L); add(P, lb, gap(2.5));
      add(P, ctaRow(spec));
      fitLater(t, box, 8, 3.6);
      if ((spec.items || []).length > 6) note("A list shows at most 6 items.");
    },
    product(spec, T, S, W, H) {        // product photo on a coloured stage
      S.appendChild(h("div", "layer", null, `background:radial-gradient(70% 55% at 50% 45%, ${hexA(T.accent, 0.35)} 0%, ${hexA(T.bg, 0)} 70%)`));
      const P = h("div", "pad"); S.appendChild(P);
      add(P, topRow(spec, T));
      const pic = h("div", null, null, "flex:1 1 auto;min-height:0;position:relative;margin:calc(var(--u)*2) 0");
      if (spec.photo) { const im = h("img", null, null, "position:absolute;inset:0;width:100%;height:100%;object-fit:contain;filter:drop-shadow(0 calc(var(--u)*3) calc(var(--u)*4) rgba(0,0,0,.35))"); im.src = imgSrc(spec.photo); im.onerror = () => note(`Picture not found: ${spec.photo}`); pic.appendChild(im); }
      add(P, pic, eyebrow(spec.eyebrow), gap(1.6));
      const [box, t] = headline(spec, "end"); box.style.flex = "0 0 auto"; box.style.height = 0.14 * H + "px"; add(P, box, gap(1.6));
      const r = h("div", "row");
      if (spec.price) r.appendChild(h("div", "num", esc(spec.price), "font-size:calc(var(--u)*6);color:var(--accent)"));
      (spec.features || []).slice(0, 4).forEach((f) => r.appendChild(h("div", "chip", esc(f))));
      add(P, r, gap(2.4), ctaRow(spec));
      fitLater(t, box, 8, 3.6);
    },
  };

  function buildPost(spec, T, W, H, host) {
    const S = h("div", "stage"); S.dataset.slide = "";
    const layout = LAYOUTS[spec.layout] ? spec.layout : (spec.photo ? "hero" : "type");
    if (spec.layout && !LAYOUTS[spec.layout]) note(`Unknown layout "${spec.layout}": used ${layout}. Layouts: ${Object.keys(LAYOUTS).join(", ")}`);
    if (!(spec.photo && (layout === "hero" || layout === "event"))) S.appendChild(background(T, spec.background, spec.title || "x", W, H));
    LAYOUTS[layout](spec, T, S, W, H);
    if (spec.grain !== false) S.appendChild(grain());
    host.appendChild(S);
    return S;
  }

  // ------------------------------------------------------------------ reels: scenes on a timeline, drawn as a pure function of t
  const SCENE_LEN = { hook: 2.4, text: 2.4, points: 0, stat: 2.6, photo: 2.6, quote: 3.2, cta: 3 };
  function buildReel(spec, T, W, H, host) {
    const S = h("div", "stage"); host.appendChild(S);
    const bg = background(T, spec.background, spec.brand && (spec.brand.name || spec.brand) || "reel", W, H); S.appendChild(bg);
    const scenesHost = h("div", "layer"); S.appendChild(scenesHost);
    const g = grain(); S.appendChild(g);
    const top = h("div", null, null, "position:absolute;left:var(--pad);right:var(--pad);top:calc(var(--pad)*.8);display:flex;flex-direction:column;gap:calc(var(--u)*2.4);z-index:3");
    const bars = h("div", null, null, "display:flex;gap:calc(var(--u)*.8)");
    top.appendChild(bars); top.appendChild(topRow(spec, T)); S.appendChild(top);

    const scenes = (spec.scenes || []).map((sc) => (typeof sc === "string" ? { type: "text", text: sc } : sc));
    if (!scenes.length) note("A reel needs scenes.");
    const want = scenes.map((sc) => { const ty = SCENE_LEN[sc.type] != null ? sc.type : "text"; const w = String(sc.text || sc.title || sc.quote || "").split(/\s+/).filter(Boolean).length;
      return clamp(sc.duration || (ty === "points" ? 1.0 + 0.75 * (sc.items || []).length : Math.max(SCENE_LEN[ty], 1.3 + w * 0.24)), 1.2, 8); });
    const sum = want.reduce((a, b) => a + b, 0);
    const k = spec.duration ? clamp(spec.duration / sum, 0.55, 2) : 1;
    if (spec.duration && Math.abs(sum * k - spec.duration) > 1) note(`Asked for ${spec.duration} s but the scenes need about ${Math.round(sum * k)} s: use ${Math.abs(sum * k - spec.duration) > 0 && sum * k > spec.duration ? "fewer scenes or fewer words" : "more scenes"}.`);
    let t0 = 0;
    const built = scenes.map((sc, i) => {
      const type = SCENE_LEN[sc.type] != null ? sc.type : "text";
      if (sc.type && SCENE_LEN[sc.type] == null) note(`Unknown scene type "${sc.type}": used text. Types: ${Object.keys(SCENE_LEN).join(", ")}`);
      const words = String(sc.text || sc.title || sc.quote || "").split(/\s+/).filter(Boolean).length;
      void words; const len = sc.duration ? want[i] : Math.max(1.1, want[i] * k);
      const el = h("div", "layer scene", null, "opacity:0");
      scenesHost.appendChild(el);
      const s = { i, type, sc, start: t0, end: t0 + len, el, parts: [] };
      SCENES[type](s, T, W, H);
      t0 += len;
      bars.appendChild(h("div", null, '<i style="display:block;height:100%;width:0;background:var(--ink);border-radius:99px"></i>', "flex:1;height:calc(var(--u)*.55);border-radius:99px;background:var(--faint);overflow:hidden"));
      return s;
    });
    const total = t0;
    if (spec.progress === false) bars.style.display = "none";
    const blobs = [...bg.querySelectorAll(".blob")];

    function frame(t) {
      t = clamp(t, 0, total - 1e-4);
      blobs.forEach((b, i) => { const k = 1 + i * 0.37; b.style.transform = `translate(${Math.sin(t * 0.35 * k + i) * W * 0.08}px,${Math.cos(t * 0.28 * k + i * 2) * H * 0.06}px) scale(${1 + 0.06 * Math.sin(t * 0.5 + i)})`; });
      g.style.transform = `translate(${(hash("g" + Math.floor(t * 12)) % 40) - 20}px,${(hash("h" + Math.floor(t * 12)) % 40) - 20}px)`;
      [...bars.children].forEach((bar, i) => { const s = built[i]; bar.firstChild.style.width = (clamp((t - s.start) / (s.end - s.start), 0, 1) * 100) + "%"; });
      for (const s of built) {
        const X = 0.3;                                         // exit: lift and fade at the end of the scene, no overlap
        const last = s === built[built.length - 1];
        const vis = t >= s.start && (t < s.end || last);
        s.el.style.display = vis ? "" : "none";
        if (!vis) continue;
        const local = t - s.start, len = s.end - s.start;
        const outP = last ? 0 : ease.inOut((local - (len - X)) / X);
        s.el.style.opacity = clamp(1 - outP, 0, 1);
        s.el.style.transform = `translateY(${-outP * H * 0.035}px) scale(${1 - outP * 0.02})`;
        for (const p of s.parts) p(local, len);
      }
    }
    window.__studioFrame = frame;
    window.__renderFrame = frame;             // the older renderers call this
    window.__studioDuration = Math.round(total * 100) / 100;
    window.__studioScenes = built.map((s) => [s.start, s.end, s.type]);
    return frame;
  }
  const SCENES = {};
  // words rise from a mask, one after another
  function maskWords(container, html, T) {
    container.innerHTML = html.replace(/(<em class="em">)([^<]*)(<\/em>)/g, (m, a, w, b) => w.split(/\s+/).map((x) => `${a}${x}${b}`).join(" "));
    const words = [];
    const walk = (node) => {
      [...node.childNodes].forEach((n) => {
        if (n.nodeType === 3) {
          const frag = document.createDocumentFragment();
          n.textContent.split(/(\s+)/).forEach((w) => {
            if (!w) return;
            if (/^\s+$/.test(w)) { frag.appendChild(document.createTextNode(" ")); return; }
            const o = h("span", null, null, "display:inline-block;overflow:hidden;vertical-align:top;padding-bottom:.08em;margin-bottom:-.08em");
            const i = h("span", null, esc(w), "display:inline-block;will-change:transform"); o.appendChild(i); frag.appendChild(o); words.push(i);
          });
          n.replaceWith(frag);
        } else if (n.nodeType === 1 && n.tagName !== "BR") walk(n);
      });
    };
    walk(container);
    return words;
  }
  function animWords(words, local, start, stagger) {
    words.forEach((w, i) => { const p = ease.spring((local - start - i * stagger) / 0.55); w.style.transform = `translateY(${(1 - p) * 110}%)`; });
  }
  const rise = (el, local, start, dist = 6) => { const p = ease.out((local - start) / 0.6); el.style.opacity = p; el.style.transform = `translateY(${(1 - p) * dist}vh)`; };

  SCENES.hook = SCENES.text = (s, T, W, H) => {
    const sc = s.sc; const big = s.type === "hook";
    const P = h("div", "pad", null, `top:${H * 0.2}px;bottom:${H * 0.12}px;justify-content:center`); s.el.appendChild(P);
    let eb = null; if (sc.eyebrow) { eb = eyebrow(sc.eyebrow); add(P, eb, gap(3)); }
    const box = h("div", "fitbox center", null, `flex:1 1 auto`); const t = h("h1", "display"); box.appendChild(t); P.appendChild(box);
    const words = maskWords(t, rich(sc.text || sc.title || ""), T);
    let sub = null; if (sc.sub) { sub = h("p", "sub", rich(sc.sub)); add(P, gap(3), sub); }
    fitLater(t, box, big ? 17 : 11, 5);
    s.parts.push((local) => { if (eb) rise(eb, local, 0.05); animWords(words, local, 0.12, big ? 0.07 : 0.05); if (sub) rise(sub, local, 0.35 + words.length * 0.05); });
  };
  SCENES.points = (s, T, W, H) => {
    const sc = s.sc;
    const P = h("div", "pad", null, `top:${H * 0.17}px;bottom:${H * 0.1}px;justify-content:center`); s.el.appendChild(P);
    let tt = null; if (sc.title) { tt = h("h2", "display", rich(sc.title), "font-size:calc(var(--u)*8.5)"); add(P, tt, gap(3)); }
    const L = h("div", "list reel-list"); const items = (sc.items || []).slice(0, 5);
    if (!document.getElementById("reel-list-css")) { const st = h("style", null, ".reel-list .it h4{font-size:calc(var(--u)*6.2)}.reel-list .it .n{font-size:calc(var(--u)*2.8)}.reel-list .it{padding:calc(var(--u)*3.4) 0;grid-template-columns:calc(var(--u)*9) 1fr}.reel-list .it p{font-size:calc(var(--u)*3.2)}"); st.id = "reel-list-css"; document.head.appendChild(st); }
    const rows = items.map((it, i) => { const o = typeof it === "string" ? { title: it } : it;
      const r = h("div", "it", `<div class="n">${String(i + 1).padStart(2, "0")}</div><div><h4>${rich(o.title || "")}</h4>${o.text ? `<p>${esc(o.text)}</p>` : ""}</div>`); L.appendChild(r); return r; });
    const lb = h("div", "fitbox", null, "flex:0 1 auto"); lb.appendChild(L); P.appendChild(lb);
    if (tt) fitLater(tt, P, 8.5, 4.5);
    s.parts.push((local, len) => { if (tt) rise(tt, local, 0.05, 3); const st = Math.min(0.62, Math.max(0.2, (len - 1.3) / Math.max(1, rows.length))); const d0 = Math.min(0.45, len * 0.12); rows.forEach((r, i) => { const p = ease.back((local - d0 - i * st) / 0.5); r.style.opacity = clamp(p, 0, 1); r.style.transform = `translateX(${(1 - p) * -8}vw)`; }); });
  };
  SCENES.stat = (s, T, W, H) => {
    const sc = s.sc;
    const P = h("div", "pad", null, `top:${H * 0.2}px;bottom:${H * 0.14}px;justify-content:center`); s.el.appendChild(P);
    const raw = String(sc.value != null ? sc.value : sc.stat || "0");
    const m = raw.match(/^([^\d-]*)(-?[\d.,]+)(.*)$/);
    const pre = m ? m[1] : "", target = m ? parseFloat(m[2].replace(/,/g, "")) : 0, suf = m ? m[3] : raw, decimals = m && m[2].includes(".") ? m[2].split(".")[1].length : 0, comma = m && m[2].includes(",");
    const box = h("div", "fitbox", null, `height:${H * 0.24}px;flex:none;justify-content:flex-end`);
    const n = h("div", "num", esc(raw), "color:var(--accent);white-space:nowrap"); box.appendChild(n); P.appendChild(box);
    const lab = h("h2", "display", rich(sc.label || sc.text || ""), "font-size:calc(var(--u)*7);margin-top:calc(var(--u)*2.4)"); P.appendChild(lab);
    let sub = null; if (sc.sub) { sub = h("p", "sub", rich(sc.sub)); add(P, gap(2), sub); }
    fitLater(n, box, 32, 10);
    const fmt = (v) => { let x = v.toFixed(decimals); if (comma) x = x.replace(/\B(?=(\d{3})+(?!\d))/g, ","); return pre + x + suf; };
    s.parts.push((local, len) => { const p = ease.out((local - 0.1) / Math.max(0.5, Math.min(1.3, len * 0.5))); n.textContent = m ? fmt(target * p) : raw; n.style.transform = `scale(${0.9 + 0.1 * ease.back(local / 0.6)})`; n.style.transformOrigin = "left bottom";
      rise(lab, local, 0.35, 3); if (sub) rise(sub, local, 0.6, 3); });
  };
  SCENES.photo = (s, T, W, H) => {
    const sc = s.sc;
    const ph = h("div", "layer", null, "overflow:hidden"); const im = photoEl(sc.photo || sc.src, sc.photoPosition); ph.appendChild(im); s.el.appendChild(ph);
    s.el.appendChild(h("div", "scrim", null, `background:linear-gradient(180deg,${hexA(T.bg, 0.5)} 0%,${hexA(T.bg, 0)} 25%,${hexA(T.bg, 0)} 50%,${hexA(T.bg, 0.92)} 100%)`));
    const P = h("div", "pad", null, `top:auto;height:${H * 0.32}px;justify-content:flex-end`); s.el.appendChild(P);
    const box = h("div", "fitbox end", null, "flex:1 1 auto"); const t = h("h1", "display"); box.appendChild(t); P.appendChild(box);
    const words = maskWords(t, rich(sc.text || sc.caption || ""), T);
    fitLater(t, box, 10, 4.5);
    const dir = s.i % 2 ? 1 : -1;
    s.parts.push((local, len) => { const k = local / len; im.style.transform = `scale(${1.12 - 0.08 * k}) translateX(${dir * (k - 0.5) * 3}%)`; animWords(words, local, 0.3, 0.05); });
  };
  SCENES.quote = (s, T, W, H) => {
    const sc = s.sc;
    const P = h("div", "pad", null, `top:${H * 0.2}px;bottom:${H * 0.14}px;justify-content:center`); s.el.appendChild(P);
    const q = h("div", "qmark", "“"); P.appendChild(q);
    const box = h("div", "fitbox center", null, "flex:1 1 auto"); const t = h("h1", "display"); box.appendChild(t); P.appendChild(box);
    const words = maskWords(t, rich(sc.quote || sc.text || ""), T);
    const by = h("div", "meta", esc(sc.author ? "— " + sc.author : ""), "margin-top:calc(var(--u)*3)"); P.appendChild(by);
    fitLater(t, box, 8.5, 4);
    s.parts.push((local) => { rise(q, local, 0, 2); animWords(words, local, 0.2, 0.035); rise(by, local, 0.5 + words.length * 0.035, 2); });
  };
  SCENES.cta = (s, T, W, H) => {
    const sc = s.sc; const name = sc.brand || (s.brandName || "");
    const P = h("div", "pad", null, `top:${H * 0.16}px;bottom:${H * 0.14}px;justify-content:center;align-items:center;text-align:center`); s.el.appendChild(P);
    let mk = null; if (sc.mark && sc.mark !== "none") { mk = h("div", null, markSVG(sc.mark, sc.title || name || "S", T.ink, T.accent, { font: T.display.replace(/'/g, ""), letterColor: T.bg }), "width:calc(var(--u)*18);height:calc(var(--u)*18)"); add(P, mk, gap(4)); }
    const box = h("div", "fitbox center", null, `flex:0 1 auto;height:${H * 0.22}px;width:100%;align-items:center`); const t = h("h1", "display", rich(sc.title || sc.text || ""), "text-align:center"); box.appendChild(t); P.appendChild(box);
    let sub = null; if (sc.sub) { sub = h("p", "sub", rich(sc.sub), "text-align:center"); add(P, gap(2), sub); }
    const row = h("div", "row", null, "justify-content:center;margin-top:calc(var(--u)*4.5)");
    let c = null, u = null;
    if (sc.button) { c = h("div", "cta", esc(sc.button) + ARROW); row.appendChild(c); }
    if (sc.url) { u = h("div", "ghost", esc(sc.url), "font-size:calc(var(--u)*2.6)"); row.appendChild(u); }
    P.appendChild(row);
    fitLater(t, box, 13, 5);
    s.parts.push((local) => {
      if (mk) { const p = ease.spring(local / 0.7); mk.style.transform = `scale(${0.4 + 0.6 * p}) rotate(${(1 - p) * -40}deg)`; mk.style.opacity = clamp(local / 0.25, 0, 1); }
      rise(t, local, 0.15, 3); if (sub) rise(sub, local, 0.35, 2); if (c) rise(c, local, 0.5, 2); if (u) rise(u, local, 0.6, 2);
    });
  };

  // ------------------------------------------------------------------ logo
  function logoSVG(spec, variant) {
    const T = theme(spec);
    const dark = variant === "dark";
    const ink = dark ? "#ffffff" : (spec.ink || "#111111");
    const lightInk = T.dark ? "#14161c" : T.ink;
    const c1 = spec.color || (dark ? "#ffffff" : lightInk), c2 = spec.accent || T.accent;
    const mark = MARKS.includes(spec.mark) ? spec.mark : MARKS[hash(spec.name || "x") % (MARKS.length - 1)];
    const font = (spec.font || T.display).replace(/'/g, "");
    const name = spec.name || "Brand";
    const fs = 56, w = Math.round(150 + name.length * fs * 0.6 + 40);
    const inner = markSVG(mark, name, c1, c2, { animate: spec.animate !== false, font, letterColor: dark ? "#111" : "#fff" }).replace(/^<svg[^>]*>/, "").replace(/<\/svg>$/, "");
    return `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 ${w} 140" width="${w * 2}" height="280">
      <g transform="translate(20 20)">${inner}</g>
      <text x="140" y="${spec.tagline ? 76 : 88}" font-family="${font},Inter,Segoe UI,sans-serif" font-weight="${spec.weight || 700}" font-size="${fs}" letter-spacing="-1.2" fill="${ink}">${esc(name)}</text>
      ${spec.tagline ? `<text x="142" y="110" font-family="JetBrains Mono,Consolas,monospace" font-size="15" letter-spacing="3" fill="${dark ? "rgba(255,255,255,.6)" : "rgba(0,0,0,.55)"}">${esc(String(spec.tagline).toUpperCase())}</text>` : ""}
    </svg>`;
  }
  function buildLogo(spec, host) {
    const T = theme(spec);
    const W = 1600, H = 1000;
    const S = h("div", "stage", null, `width:${W}px;height:${H}px;display:grid;grid-template-columns:1fr 1fr;grid-template-rows:1.25fr 1fr;background:#fff`);
    const mark = MARKS.includes(spec.mark) ? spec.mark : MARKS[hash(spec.name || "x") % (MARKS.length - 1)];
    const font = (spec.font || T.display).replace(/'/g, "");
    const cell = (bg, html, span) => h("div", null, html, `background:${bg};display:flex;align-items:center;justify-content:center;${span ? "grid-column:1/3;" : ""}`);
    S.appendChild(cell("#f6f5f2", `<div style="width:78%">${logoSVG(spec, "light").replace(/width="\d+" height="\d+"/, 'width="100%"')}</div>`, true));
    S.appendChild(cell(T.dark ? T.bg : "#0d0d10", `<div style="width:88%">${logoSVG(spec, "dark").replace(/width="\d+" height="\d+"/, 'width="100%"')}</div>`));
    S.appendChild(cell(T.accent, `<div style="width:34%;background:#fff;border-radius:22%;padding:6%;box-shadow:0 20px 50px rgba(0,0,0,.25)">${markSVG(mark, spec.name, spec.color || (T.dark ? "#14161c" : T.ink), T.accent, { animate: spec.animate !== false, font, letterColor: "#fff" })}</div>`));
    host.appendChild(S);
    window.__studioLogoSVG = { light: logoSVG(spec, "light"), dark: logoSVG(spec, "dark"), mark: markSVG(mark, spec.name, spec.color || (T.dark ? "#14161c" : T.ink), T.accent, { animate: spec.animate !== false, font }) };
    return S;
  }

  // ------------------------------------------------------------------ entry point
  async function render(spec) {
    spec = spec || {};
    const kind = spec.kind || (spec.scenes ? "reel" : spec.slides ? "carousel" : spec.mark || spec.kind === "logo" ? "logo" : "post");
    const T = theme(spec);
    const host = document.getElementById("studio") || document.body;
    host.innerHTML = "";
    let W, H;
    if (kind === "reel") [W, H] = sizeOf(spec, "9:16");
    else if (kind === "logo") [W, H] = [1600, 1000];
    else [W, H] = sizeOf(spec, "portrait");
    const st = h("style", null, css(T, W, H)); document.head.appendChild(st);
    if (document.fonts && document.fonts.ready) { try { await document.fonts.ready; } catch (e) { /* ignore */ } }
    const U = Math.min(W, H) / 100;
    if (kind === "post") buildPost(spec, T, W, H, host);
    else if (kind === "carousel") {
      host.style.cssText = "display:flex;flex-direction:column;gap:0";
      const slides = spec.slides || []; if (!slides.length) note("A carousel needs slides.");
      slides.forEach((sl, i) => {
        const s = Object.assign({ brand: spec.brand, background: spec.background, tag: `${String(i + 1).padStart(2, "0")} / ${String(slides.length).padStart(2, "0")}` }, sl);
        const S = buildPost(s, T, W, H, host);
        if (i < slides.length - 1 && H >= W && !spec.pdf) S.appendChild(h("div", "counter", "SWIPE →", "position:absolute;right:var(--pad);bottom:calc(var(--pad)*.55)"));
      });
    } else if (kind === "reel") buildReel(spec, T, W, H, host);
    else buildLogo(spec, host);
    await new Promise((r) => requestAnimationFrame(() => r()));
    await Promise.all([...document.images].map((im) => (im.complete ? 1 : new Promise((r) => { im.onload = im.onerror = r; }))));
    runFits(U);
    if (kind === "reel" && window.__studioFrame) {
      window.__studioFrame(0);
      if (!window.__STUDIO_CAPTURE && !window.__BC_VIDEO_CAPTURE) {           // live preview: loop in real time
        const t0 = performance.now();
        const loop = () => { window.__studioFrame(((performance.now() - t0) / 1000) % window.__studioDuration); requestAnimationFrame(loop); };
        requestAnimationFrame(loop);
      }
    }
    window.__studioKind = kind; window.__studioSize = [W, H];
    window.__studioReady = true;
  }

  window.Studio = { render, logoSVG, markSVG, THEMES, LAYOUTS: Object.keys(LAYOUTS), SCENES: Object.keys(SCENE_LEN), MARKS };
})();
