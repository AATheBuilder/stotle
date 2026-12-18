/* Apostate Procedural Vector & Editorial Craft SDK (window.Craft)
 * Deterministic offline math helpers so SVG posters, charts, and generative art
 * have razor-sharp Bezier curves, contours, guilloche rings, isometric 3D,
 * torn-paper edges, halftones, and print filters without blind coordinate guessing.
 */
(function (global) {
  'use strict';

  const fmt = (n) => Number(n).toFixed(2).replace(/\.00$/, '');

  // 1. Deterministic PRNG (Mulberry32)
  function rng(seed = 42) {
    let a = (seed >>> 0) || 1;
    return function () {
      a |= 0;
      a = (a + 0x6d2b79f5) | 0;
      let t = Math.imul(a ^ (a >>> 15), 1 | a);
      t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
      return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
    };
  }

  // 2. Smooth 2D Value-Gradient Noise + FBM (0..1)
  function hash2(ix, iy, seed) {
    let h = Math.imul(ix, 374761393) + Math.imul(iy, 668265263) + Math.imul(seed | 0, 1442695041);
    h = (h ^ (h >>> 13)) * 1274126177;
    return ((h ^ (h >>> 16)) >>> 0) / 4294967296;
  }

  function smoothstep(t) {
    return t * t * (3 - 2 * t);
  }

  function noise2D(x, y, seed = 42) {
    const ix = Math.floor(x);
    const iy = Math.floor(y);
    const fx = smoothstep(x - ix);
    const fy = smoothstep(y - iy);
    const a = hash2(ix, iy, seed);
    const b = hash2(ix + 1, iy, seed);
    const c = hash2(ix, iy + 1, seed);
    const d = hash2(ix + 1, iy + 1, seed);
    return a + (b - a) * fx + (c - a) * fy + (a - b - c + d) * fx * fy;
  }

  function fbm(x, y, octaves = 4, seed = 42) {
    let val = 0;
    let amp = 0.5;
    let freq = 1;
    let norm = 0;
    for (let i = 0; i < octaves; i++) {
      val += amp * noise2D(x * freq, y * freq, seed + i * 97);
      norm += amp;
      amp *= 0.5;
      freq *= 2.02;
    }
    return val / (norm || 1);
  }

  // 3. Smooth Catmull-Rom -> Cubic Bezier SVG Path
  function spline(points, tension = 0.5, closed = false) {
    if (!points || points.length < 2) return '';
    if (points.length === 2) {
      return `M ${fmt(points[0][0])} ${fmt(points[0][1])} L ${fmt(points[1][0])} ${fmt(points[1][1])}`;
    }
    const pts = points.slice();
    const n = pts.length;
    const getPt = (i) => {
      if (closed) return pts[(i + n) % n];
      if (i < 0) return [pts[0][0] * 2 - pts[1][0], pts[0][1] * 2 - pts[1][1]];
      if (i >= n) return [pts[n - 1][0] * 2 - pts[n - 2][0], pts[n - 1][1] * 2 - pts[n - 2][1]];
      return pts[i];
    };
    const k = tension / 3;
    let d = `M ${fmt(pts[0][0])} ${fmt(pts[0][1])}`;
    const limit = closed ? n : n - 1;
    for (let i = 0; i < limit; i++) {
      const p0 = getPt(i - 1);
      const p1 = getPt(i);
      const p2 = getPt(i + 1);
      const p3 = getPt(i + 2);
      const cp1x = p1[0] + (p2[0] - p0[0]) * k;
      const cp1y = p1[1] + (p2[1] - p0[1]) * k;
      const cp2x = p2[0] - (p3[0] - p1[0]) * k;
      const cp2y = p2[1] - (p3[1] - p1[1]) * k;
      d += ` C ${fmt(cp1x)} ${fmt(cp1y)}, ${fmt(cp2x)} ${fmt(cp2y)}, ${fmt(p2[0])} ${fmt(p2[1])}`;
    }
    if (closed) d += ' Z';
    return d;
  }

  // 4. Smooth Organic Closed Blob Silhouette
  function blob(opts = {}) {
    const cx = opts.cx ?? 540;
    const cy = opts.cy ?? 675;
    const r = opts.r ?? 240;
    const count = opts.points ?? 9;
    const wobble = opts.wobble ?? 0.2;
    const rand = rng(opts.seed ?? 7);
    const pts = [];
    for (let i = 0; i < count; i++) {
      const ang = (i / count) * Math.PI * 2;
      const rad = r * (1 + (rand() * 2 - 1) * wobble);
      pts.push([cx + Math.cos(ang) * rad, cy + Math.sin(ang) * rad]);
    }
    return spline(pts, 0.55, true);
  }

  // 5. Marching-Squares Topographic Contour Paths
  function contours(opts = {}) {
    const width = opts.width ?? 1080;
    const height = opts.height ?? 1350;
    const cols = opts.cols ?? 56;
    const rows = opts.rows ?? 70;
    const levels = opts.levels ?? 10;
    const scale = opts.scale ?? 0.055;
    const seed = opts.seed ?? 11;
    const fieldFn = opts.fn || ((nx, ny) => fbm(nx / scale * 0.06, ny / scale * 0.06, 4, seed));

    const grid = [];
    let minV = Infinity;
    let maxV = -Infinity;
    for (let r = 0; r <= rows; r++) {
      const row = [];
      for (let c = 0; c <= cols; c++) {
        const v = fieldFn(c / cols, r / rows);
        if (v < minV) minV = v;
        if (v > maxV) maxV = v;
        row.push(v);
      }
      grid.push(row);
    }

    const dx = width / cols;
    const dy = height / rows;
    const lerp = (a, b, va, vb, iso) => {
      const t = Math.abs(vb - va) < 1e-6 ? 0.5 : (iso - va) / (vb - va);
      return a + Math.max(0, Math.min(1, t)) * (b - a);
    };

    const out = [];
    for (let li = 1; li <= levels; li++) {
      const t = li / (levels + 1);
      const iso = minV + t * (maxV - minV);
      let d = '';
      for (let r = 0; r < rows; r++) {
        for (let c = 0; c < cols; c++) {
          const v0 = grid[r][c];
          const v1 = grid[r][c + 1];
          const v2 = grid[r + 1][c + 1];
          const v3 = grid[r + 1][c];
          const idx =
            (v0 >= iso ? 8 : 0) |
            (v1 >= iso ? 4 : 0) |
            (v2 >= iso ? 2 : 0) |
            (v3 >= iso ? 1 : 0);
          if (idx === 0 || idx === 15) continue;
          const x0 = c * dx;
          const y0 = r * dy;
          const top = [lerp(x0, x0 + dx, v0, v1, iso), y0];
          const right = [x0 + dx, lerp(y0, y0 + dy, v1, v2, iso)];
          const bottom = [lerp(x0, x0 + dx, v3, v2, iso), y0 + dy];
          const left = [x0, lerp(y0, y0 + dy, v0, v3, iso)];
          const seg = (p, q) => { d += `M ${fmt(p[0])} ${fmt(p[1])} L ${fmt(q[0])} ${fmt(q[1])} `; };
          if (idx === 1 || idx === 14) seg(left, bottom);
          else if (idx === 2 || idx === 13) seg(bottom, right);
          else if (idx === 3 || idx === 12) seg(left, right);
          else if (idx === 4 || idx === 11) seg(top, right);
          else if (idx === 5) { seg(left, top); seg(bottom, right); }
          else if (idx === 6 || idx === 9) seg(top, bottom);
          else if (idx === 7 || idx === 8) seg(left, top);
          else if (idx === 10) { seg(top, right); seg(left, bottom); }
        }
      }
      if (d) out.push({ level: li - 1, t, d: d.trim() });
    }
    return out;
  }

  // 6. Guilloche / Spirograph Precision Vector Path (returns `d` string, or `<path>` element if `opts.stroke` is provided)
  function guilloche(opts = {}) {
    const isStampMode = opts.R === undefined && opts.r !== undefined;
    const cx = opts.cx ?? (isStampMode ? 0 : 540);
    const cy = opts.cy ?? (isStampMode ? 0 : 675);
    const R = opts.R ?? (isStampMode ? opts.r : 300);
    const r = isStampMode ? Math.max(4, R / (opts.waves ?? 12)) : (opts.r ?? 88);
    const p = opts.p ?? (isStampMode ? (opts.amplitude ?? r * 1.4) : 135);
    const turns = opts.turns ?? (isStampMode ? 1 : 11);
    const steps = opts.steps ?? (isStampMode ? 360 : 900);
    const epi = !!opts.epitrochoid;
    let d = '';
    for (let i = 0; i <= steps; i++) {
      const t = (i / steps) * Math.PI * 2 * turns;
      const x = epi
        ? cx + (R + r) * Math.cos(t) - p * Math.cos(((R + r) / r) * t)
        : cx + (R - r) * Math.cos(t) + p * Math.cos(((R - r) / r) * t);
      const y = epi
        ? cy + (R + r) * Math.sin(t) - p * Math.sin(((R + r) / r) * t)
        : cy + (R - r) * Math.sin(t) - p * Math.sin(((R - r) / r) * t);
      d += (i === 0 ? 'M ' : ' L ') + `${fmt(x)} ${fmt(y)}`;
    }
    if (opts.stroke) {
      return `<path d="${d}" fill="${opts.fill || 'none'}" stroke="${opts.stroke}" stroke-width="${opts.strokeWidth ?? 1.2}"/>`;
    }
    return d;
  }

  // 7. Radial Sunburst / Geometric Wedge Burst
  function sunburst(opts = {}) {
    const cx = opts.cx ?? 540;
    const cy = opts.cy ?? 675;
    const innerR = opts.innerR ?? 60;
    const outerR = opts.outerR ?? 480;
    const rays = opts.rays ?? 32;
    const duty = opts.duty ?? 0.45;
    const twist = ((opts.twist ?? 0) * Math.PI) / 180;
    const step = (Math.PI * 2) / rays;
    let d = '';
    for (let i = 0; i < rays; i++) {
      const a0 = i * step;
      const a1 = a0 + step * duty;
      const x0 = cx + Math.cos(a0) * innerR;
      const y0 = cy + Math.sin(a0) * innerR;
      const x1 = cx + Math.cos(a0 + twist) * outerR;
      const y1 = cy + Math.sin(a0 + twist) * outerR;
      const x2 = cx + Math.cos(a1 + twist) * outerR;
      const y2 = cy + Math.sin(a1 + twist) * outerR;
      const x3 = cx + Math.cos(a1) * innerR;
      const y3 = cy + Math.sin(a1) * innerR;
      d += `M ${fmt(x0)} ${fmt(y0)} L ${fmt(x1)} ${fmt(y1)} L ${fmt(x2)} ${fmt(y2)} L ${fmt(x3)} ${fmt(y3)} Z `;
    }
    return d.trim();
  }

  // 8. Torn-Paper / Deckle Edge Path (supports closing into a full paper sheet)
  function tornEdge(opts = {}) {
    const x1 = opts.x1 ?? 0;
    const y1 = opts.y1 ?? 500;
    const x2 = opts.x2 ?? 1080;
    const y2 = opts.y2 ?? 500;
    const steps = opts.steps ?? 54;
    const amp = opts.amp ?? 14;
    const seed = opts.seed ?? 19;
    const dx = x2 - x1;
    const dy = y2 - y1;
    const len = Math.hypot(dx, dy) || 1;
    const nx = -dy / len;
    const ny = dx / len;

    let d = '';
    for (let i = 0; i <= steps; i++) {
      const t = i / steps;
      const n = (fbm(t * 9.5, seed * 0.13, 3, seed) - 0.5) * 2 * amp;
      const micro = (hash2(i, seed, 31) - 0.5) * amp * 0.42;
      const off = (i === 0 || i === steps) ? 0 : (n + micro);
      const px = x1 + dx * t + nx * off;
      const py = y1 + dy * t + ny * off;
      d += (i === 0 ? 'M ' : ' L ') + `${fmt(px)} ${fmt(py)}`;
    }
    if (Array.isArray(opts.closeTo) && opts.closeTo.length >= 2) {
      for (let k = 0; k < opts.closeTo.length; k += 2) {
        d += ` L ${fmt(opts.closeTo[k])} ${fmt(opts.closeTo[k + 1])}`;
      }
      d += ' Z';
    }
    return d;
  }

  // 9. Halftone Dot Shader Markup (supports BOTH `{ cx, cy, r }` radial disc mode AND `{ x, y, width, height }` box mode)
  function halftone(opts = {}) {
    const isRadial = opts.cx !== undefined && opts.cy !== undefined;
    const radOuter = opts.r ?? 160;
    const x0 = isRadial ? (opts.cx - radOuter) : (opts.x ?? 0);
    const y0 = isRadial ? (opts.cy - radOuter) : (opts.y ?? 0);
    const w = isRadial ? radOuter * 2 : (opts.width ?? 1080);
    const h = isRadial ? radOuter * 2 : (opts.height ?? 1350);
    const spacing = opts.spacing ?? opts.gap ?? 18;
    const minR = opts.minR ?? 0.6;
    const maxR = opts.maxR ?? 7.2;
    const color = opts.color ?? 'currentColor';
    const opAttr = opts.opacity !== undefined ? ` opacity="${opts.opacity}"` : '';
    const fn = opts.fn || ((nx, ny) => Math.max(0, 1 - Math.hypot(nx - 0.5, ny - 0.5) * (isRadial ? 2.0 : 1.35)));

    let svg = '';
    for (let y = y0 + spacing * 0.5; y < y0 + h; y += spacing) {
      const rowIdx = Math.round((y - y0) / spacing);
      const xShift = (rowIdx % 2) * spacing * 0.5;
      for (let x = x0 + spacing * 0.5 + xShift; x < x0 + w; x += spacing) {
        if (isRadial && Math.hypot(x - opts.cx, y - opts.cy) > radOuter) continue;
        const v = Math.max(0, Math.min(1, fn((x - x0) / w, (y - y0) / h)));
        const rad = minR + v * (maxR - minR);
        if (rad > 0.65) {
          svg += `<circle cx="${fmt(x)}" cy="${fmt(y)}" r="${fmt(rad)}" fill="${color}"/>`;
        }
      }
    }
    return opAttr ? `<g${opAttr}>${svg}</g>` : svg;
  }

  // 10. Isometric 3D Projection + Shaded Iso Prism Box
  function iso(ix, iy, iz = 0, ox = 540, oy = 675, scale = 1) {
    const cos30 = 0.8660254;
    const sx = ox + (ix - iy) * cos30 * scale;
    const sy = oy + ((ix + iy) * 0.5 - iz) * scale;
    return [sx, sy];
  }

  function isoBox(opts = {}) {
    const x = opts.x ?? 0;
    const y = opts.y ?? 0;
    const z = opts.z ?? 0;
    const w = opts.w ?? 120;
    const d = opts.d ?? 120;
    const h = opts.h ?? 160;
    const ox = opts.ox ?? 540;
    const oy = opts.oy ?? 675;
    const s = opts.scale ?? 1;
    const topFill = opts.top ?? '#fff1e5';
    const leftFill = opts.left ?? '#d1c2b0';
    const rightFill = opts.right ?? '#7a1f38';
    const stroke = opts.stroke ?? 'rgba(18,15,14,0.25)';
    const sw = opts.strokeWidth ?? 1.2;

    const P = (ix, iy, iz) => iso(ix, iy, iz, ox, oy, s).map(fmt).join(',');
    const topPts = `${P(x, y, z + h)} ${P(x + w, y, z + h)} ${P(x + w, y + d, z + h)} ${P(x, y + d, z + h)}`;
    const leftPts = `${P(x, y + d, z + h)} ${P(x + w, y + d, z + h)} ${P(x + w, y + d, z)} ${P(x, y + d, z)}`;
    const rightPts = `${P(x + w, y, z + h)} ${P(x + w, y + d, z + h)} ${P(x + w, y + d, z)} ${P(x + w, y, z)}`;

    return (
      `<g stroke="${stroke}" stroke-width="${sw}" stroke-linejoin="round">` +
      `<polygon points="${leftPts}" fill="${leftFill}"/>` +
      `<polygon points="${rightPts}" fill="${rightFill}"/>` +
      `<polygon points="${topPts}" fill="${topFill}"/>` +
      `</g>`
    );
  }

  // 11. Precision Sparkline / Editorial Chart Path (auto-scales Y cleanly)
  function sparkline(values, opts = {}) {
    if (!values || values.length < 2) return { linePath: '', areaPath: '', points: [] };
    const x0 = opts.x ?? 0;
    const y0 = opts.y ?? 0;
    const w = opts.width ?? 480;
    const h = opts.height ?? 140;
    const minV = opts.min ?? Math.min(...values);
    const maxV = opts.max ?? Math.max(...values);
    const span = (maxV - minV) || 1;
    const pts = values.map((v, i) => [
      x0 + (i / (values.length - 1)) * w,
      y0 + h - ((v - minV) / span) * h,
    ]);
    const linePath = opts.smooth !== false ? spline(pts, 0.42, false) : pts.map((p, i) => (i ? 'L ' : 'M ') + `${fmt(p[0])} ${fmt(p[1])}`).join(' ');
    const areaPath = `${linePath} L ${fmt(x0 + w)} ${fmt(y0 + h)} L ${fmt(x0)} ${fmt(y0 + h)} Z`;
    return { linePath, areaPath, points: pts };
  }

  // 12. Occluded Horizon Ridge Lines (Monocle / New Yorker landscape print style)
  function ridgeLines(opts = {}) {
    const w = opts.width ?? 1080;
    const yStart = opts.yStart ?? 240;
    const yEnd = opts.yEnd ?? 780;
    const rows = opts.rows ?? 18;
    const cols = opts.cols ?? 44;
    const amp = opts.amp ?? 95;
    const seed = opts.seed ?? 23;
    const bottomY = opts.bottomY ?? (yEnd + 220);
    const fills = opts.fills || ['#d5e2c8', '#b8cfa6', '#95b882', '#6f9c5d', '#4d7c42', '#2f592b'];
    const stroke = opts.stroke ?? 'rgba(20,38,24,0.38)';
    const sw = opts.strokeWidth ?? 1.4;

    let svg = '';
    for (let r = 0; r < rows; r++) {
      const t = rows > 1 ? r / (rows - 1) : 0;
      const baseY = yStart + t * (yEnd - yStart);
      const pts = [];
      for (let c = 0; c <= cols; c++) {
        const nx = c / cols;
        const env = 0.35 + 0.65 * Math.sin(nx * Math.PI);
        const h = (fbm(nx * 3.6 + r * 0.37, r * 0.61, 4, seed) - 0.45) * amp * (1 - t * 0.35) * env;
        pts.push([nx * w, baseY - h]);
      }
      const topCurve = spline(pts, 0.48, false);
      const poly = `${topCurve} L ${fmt(w)} ${fmt(bottomY)} L 0 ${fmt(bottomY)} Z`;
      const fill = fills[Math.min(fills.length - 1, Math.floor(t * fills.length))];
      svg += `<path d="${poly}" fill="${fill}"/><path d="${topCurve}" fill="none" stroke="${stroke}" stroke-width="${sw}"/>`;
    }
    return svg;
  }

  // 13. Engraved Botanical / Olive / Wheat Branch (symmetrical Bezier leaves, zero stick-trees)
  function foliageBranch(opts = {}) {
    const x1 = opts.x1 ?? 540;
    const y1 = opts.y1 ?? 760;
    const x2 = opts.x2 ?? 540;
    const y2 = opts.y2 ?? 320;
    const pairs = opts.pairs ?? 9;
    const leafLen = opts.leafLen ?? 42;
    const leafWid = opts.leafWidth ?? 13;
    const bow = opts.bow ?? 34;
    const stemColor = opts.stemColor ?? '#1E3B2A';
    const leafFill = opts.leafFill ?? '#3E7A3A';
    const leafAlt = opts.leafAlt ?? '#6BA358';
    const fruitColor = opts.fruitColor ?? null;

    const midX = (x1 + x2) * 0.5 + bow;
    const midY = (y1 + y2) * 0.5;
    const stemPts = [];
    const samples = pairs + 3;
    for (let i = 0; i <= samples; i++) {
      const t = i / samples;
      const mt = 1 - t;
      stemPts.push([
        mt * mt * x1 + 2 * mt * t * midX + t * t * x2,
        mt * mt * y1 + 2 * mt * t * midY + t * t * y2,
      ]);
    }

    let svg = `<path d="${spline(stemPts, 0.45, false)}" fill="none" stroke="${stemColor}" stroke-width="${opts.stemWidth ?? 2.6}" stroke-linecap="round"/>`;

    const makeLeaf = (ox, oy, ang, len, wid, fill) => {
      const ca = Math.cos(ang);
      const sa = Math.sin(ang);
      const tx = ox + ca * len;
      const ty = oy + sa * len;
      const nx = -sa * wid;
      const ny = ca * wid;
      const c1x = ox + ca * len * 0.38 + nx;
      const c1y = oy + sa * len * 0.38 + ny;
      const c2x = ox + ca * len * 0.72 + nx * 0.65;
      const c2y = oy + sa * len * 0.72 + ny * 0.65;
      const c3x = ox + ca * len * 0.72 - nx * 0.65;
      const c3y = oy + sa * len * 0.72 - ny * 0.65;
      const c4x = ox + ca * len * 0.38 - nx;
      const c4y = oy + sa * len * 0.38 - ny;
      return (
        `<path d="M ${fmt(ox)} ${fmt(oy)} C ${fmt(c1x)} ${fmt(c1y)}, ${fmt(c2x)} ${fmt(c2y)}, ${fmt(tx)} ${fmt(ty)} ` +
        `C ${fmt(c3x)} ${fmt(c3y)}, ${fmt(c4x)} ${fmt(c4y)}, ${fmt(ox)} ${fmt(oy)} Z" fill="${fill}"/>` +
        `<line x1="${fmt(ox)}" y1="${fmt(oy)}" x2="${fmt(ox + ca * len * 0.82)}" y2="${fmt(oy + sa * len * 0.82)}" stroke="${stemColor}" stroke-width="0.9" stroke-opacity="0.45"/>`
      );
    };

    for (let i = 1; i <= pairs; i++) {
      const idx = Math.min(stemPts.length - 2, i);
      const [px, py] = stemPts[idx];
      const [nxp, nyp] = stemPts[idx + 1];
      const tang = Math.atan2(nyp - py, nxp - px);
      const taper = Math.sin((i / (pairs + 1)) * Math.PI * 0.92 + 0.12);
      const L = leafLen * (0.55 + 0.55 * taper);
      const W = leafWid * (0.6 + 0.45 * taper);
      const spread = 0.68;
      svg += makeLeaf(px, py, tang - spread, L, W, i % 2 ? leafFill : leafAlt);
      svg += makeLeaf(px, py, tang + spread, L, W, i % 2 ? leafAlt : leafFill);
      if (fruitColor && i % 3 === 0) {
        const fx = px + Math.cos(tang + 0.95) * (L * 0.34);
        const fy = py + Math.sin(tang + 0.95) * (L * 0.34);
        svg += `<ellipse cx="${fmt(fx)}" cy="${fmt(fy)}" rx="${fmt(W * 0.52)}" ry="${fmt(W * 0.68)}" transform="rotate(${fmt((tang * 180) / Math.PI + 35)} ${fmt(fx)} ${fmt(fy)})" fill="${fruitColor}"/>`;
      }
    }
    // Terminal tip leaf
    const [tx0, ty0] = stemPts[stemPts.length - 2];
    const [tx1, ty1] = stemPts[stemPts.length - 1];
    svg += makeLeaf(tx1, ty1, Math.atan2(ty1 - ty0, tx1 - tx0), leafLen * 0.72, leafWid * 0.65, leafFill);
    return `<g>${svg}</g>`;
  }

  // 14. Sweeping Perspective Terrace / Plough Furrow Lines
  function fieldRows(opts = {}) {
    const x0 = opts.x ?? 0;
    const y0 = opts.y ?? 420;
    const w = opts.width ?? 1080;
    const h = opts.height ?? 420;
    const vx = opts.vanishX ?? w * 0.52;
    const vy = opts.vanishY ?? (y0 - 90);
    const count = opts.lines ?? 22;
    const bow = opts.bow ?? 45;
    const color = opts.color ?? '#2E4A28';
    const sw = opts.strokeWidth ?? 1.8;

    let svg = '';
    for (let i = 0; i <= count; i++) {
      const t = (i / count) * 2 - 1; // -1 .. 1
      const bx = x0 + w * 0.5 + t * w * 0.95;
      const by = y0 + h;
      const sx = vx + t * w * 0.14;
      const sy = y0;
      const mx = (sx + bx) * 0.5 + bow * (1 - Math.abs(t) * 0.4);
      const my = y0 + h * 0.46;
      const d = spline([[sx, sy], [mx, my], [bx, by]], 0.5, false);
      const op = (0.18 + (1 - Math.abs(t) * 0.5) * 0.38).toFixed(2);
      svg += `<path d="${d}" fill="none" stroke="${color}" stroke-width="${sw}" stroke-opacity="${op}"/>`;
    }
    return svg;
  }

  // 15. Woodcut / Engraving Diagonal Hatching Lines
  function hatch(opts = {}) {
    const x0 = opts.x ?? 0;
    const y0 = opts.y ?? 0;
    const w = opts.width ?? 400;
    const h = opts.height ?? 400;
    const spacing = opts.spacing ?? 9;
    const color = opts.color ?? 'currentColor';
    const op = opts.opacity ?? 0.22;
    const sw = opts.strokeWidth ?? 1.1;
    let d = '';
    for (let off = -h; off < w + h; off += spacing) {
      d += `M ${fmt(x0 + off)} ${fmt(y0)} L ${fmt(x0 + off - h * 0.7)} ${fmt(y0 + h)} `;
    }
    return `<path d="${d.trim()}" fill="none" stroke="${color}" stroke-width="${sw}" stroke-opacity="${op}"/>`;
  }

  // 16. Ready-to-Drop Editorial SVG <defs> (Luminous Zero-Darkening Grain, Soft Glow, Ink Bleed, Shadow)
  function defs(opts = {}) {
    const grainOp = opts.grainOpacity ?? 0.055;
    const glowBlur = opts.glowBlur ?? 18;
    // Note: #bc-grain works cleanly both on <rect width="100%" height="100%" fill="transparent" filter="url(#bc-grain)"/>
    // AND on shapes, outputting pure transparent-backed fine ink speckles without darkening bright skies/papers!
    return `
      <defs>
        <filter id="bc-grain" x="0%" y="0%" width="100%" height="100%" color-interpolation-filters="sRGB">
          <feTurbulence type="fractalNoise" baseFrequency="0.82" numOctaves="3" stitchTiles="stitch" result="noise"/>
          <feColorMatrix type="matrix" in="noise"
            values="0 0 0 0 0.12
                    0 0 0 0 0.10
                    0 0 0 0 0.08
                    0 0 0 ${grainOp * 1.4} -${grainOp * 0.45}"/>
        </filter>
        <filter id="bc-glow" x="-30%" y="-30%" width="160%" height="160%">
          <feGaussianBlur stdDeviation="${glowBlur}" result="blur"/>
          <feMerge><feMergeNode in="blur"/><feMergeNode in="SourceGraphic"/></feMerge>
        </filter>
        <filter id="bc-ink" x="-5%" y="-5%" width="110%" height="110%">
          <feTurbulence type="turbulence" baseFrequency="0.035" numOctaves="2" seed="5" result="turb"/>
          <feDisplacementMap in="SourceGraphic" in2="turb" scale="2.4" xChannelSelector="R" yChannelSelector="G"/>
        </filter>
        <filter id="bc-shadow" x="-15%" y="-15%" width="135%" height="135%">
          <feDropShadow dx="0" dy="14" stdDeviation="16" flood-color="#120d0c" flood-opacity="0.28"/>
        </filter>
      </defs>
    `.trim();
  }

  global.Craft = {
    rng,
    noise2D,
    fbm,
    spline,
    blob,
    contours,
    guilloche,
    sunburst,
    tornEdge,
    halftone,
    iso,
    isoBox,
    sparkline,
    ridgeLines,
    foliageBranch,
    fieldRows,
    hatch,
    defs,
  };
})(typeof window !== 'undefined' ? window : globalThis);
