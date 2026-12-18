// Small, safe Markdown renderer for Stotle (no dependencies). Escapes all HTML.
(function () {
  const esc = (s) => s.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;");
  const safeUrl = (u) => (/^(https?:|mailto:|\/gen\/|\/uploads\/|#)/i.test(u.trim()) ? u.trim() : "#");

  function inline(src) {
    const codes = [];
    let s = src.replace(/`([^`\n]+)`/g, (_, c) => { codes.push(c); return `\u0000${codes.length - 1}\u0000`; });
    s = esc(s);
    s = s.replace(/!\[([^\]]*)\]\(([^)\s]+)\)/g, (_, alt, u) => `<img class="md-img" alt="${alt}" src="${esc(safeUrl(u))}">`);
    s = s.replace(/\[([^\]]+)\]\(([^)\s]+)\)/g, (_, t, u) => `<a href="${esc(safeUrl(u))}" target="_blank" rel="noopener">${t}</a>`);
    s = s.replace(/(^|[\s(])(https?:\/\/[^\s<)]+)/g, (_, p, u) => `${p}<a href="${u}" target="_blank" rel="noopener">${u}</a>`);
    s = s.replace(/\*\*\*([^*]+)\*\*\*/g, "<strong><em>$1</em></strong>");
    s = s.replace(/\*\*([^*]+)\*\*/g, "<strong>$1</strong>").replace(/__([^_]+)__/g, "<strong>$1</strong>");
    s = s.replace(/(^|[^*\w])\*([^*\s][^*]*?)\*(?!\*)/g, "$1<em>$2</em>").replace(/(^|[^_\w])_([^_\s][^_]*?)_(?!\w)/g, "$1<em>$2</em>");
    s = s.replace(/~~([^~]+)~~/g, "<del>$1</del>");
    s = s.replace(/\u0000(\d+)\u0000/g, (_, i) => `<code>${esc(codes[+i])}</code>`);
    return s;
  }

  function table(lines) {
    const cells = (l) => l.trim().replace(/^\||\|$/g, "").split("|").map((c) => c.trim());
    const head = cells(lines[0]);
    const aligns = cells(lines[1]).map((c) => (/^:-+:$/.test(c) ? "center" : /-+:$/.test(c) ? "right" : ""));
    let h = '<div class="md-table"><table><thead><tr>';
    head.forEach((c, i) => (h += `<th${aligns[i] ? ` style="text-align:${aligns[i]}"` : ""}>${inline(c)}</th>`));
    h += "</tr></thead><tbody>";
    for (const l of lines.slice(2)) {
      h += "<tr>";
      cells(l).forEach((c, i) => (h += `<td${aligns[i] ? ` style="text-align:${aligns[i]}"` : ""}>${inline(c)}</td>`));
      h += "</tr>";
    }
    return h + "</tbody></table></div>";
  }

  function list(lines) {
    const items = [];
    for (const raw of lines) {
      const m = raw.match(/^(\s*)([-*+]|\d+[.)])\s+(.*)$/);
      if (!m) { if (items.length) items[items.length - 1].text += "\n" + raw.trim(); continue; }
      items.push({ indent: m[1].replace(/\t/g, "  ").length, ordered: /\d/.test(m[2]), start: /\d/.test(m[2]) ? parseInt(m[2], 10) : 1, text: m[3] });
    }
    const build = (from, indent) => {
      const first = items[from];
      const tag = first.ordered ? "ol" : "ul";
      let h = `<${tag}${first.ordered && first.start > 1 ? ` start="${first.start}"` : ""}>`;
      let i = from;
      while (i < items.length && items[i].indent >= indent) {
        const it = items[i++];
        let sub = "";
        if (i < items.length && items[i].indent > it.indent) { const r = build(i, items[i].indent); sub = r[0]; i = r[1]; }
        let t = it.text, box = "";
        const cb = t.match(/^\[([ xX])\]\s+(.*)$/);
        if (cb) { box = `<span class="md-check${cb[1] !== " " ? " on" : ""}"></span>`; t = cb[2]; }
        h += `<li>${box}${inline(t).replace(/\n/g, "<br>")}${sub}</li>`;
      }
      return [h + `</${tag}>`, i];
    };
    return build(0, Math.min(...items.map((x) => x.indent)))[0];
  }

  // HTML and SVG code blocks get a live preview card (Preview / Code, full screen, download)
  function hash(str) {
    let h = 5381;
    for (let i = 0; i < str.length; i++) h = ((h << 5) + h + str.charCodeAt(i)) | 0;
    return (h >>> 0).toString(36) + str.length;
  }
  function previewKind(lang, body) {
    const l = (lang || "").toLowerCase();
    const head = body.join("\n").trimStart().slice(0, 200).toLowerCase();
    if (l === "svg" || ((l === "xml" || !l) && head.startsWith("<svg")) || (l === "html" || l === "htm" || l === "xml") && head.startsWith("<svg")) return "svg";
    if (l === "html" || l === "htm" || (!l && (head.startsWith("<!doctype html") || head.startsWith("<html")))) return "html";
    return "";
  }
  function svgSrc(code) {
    let c = code.trim();
    if (!/xmlns=/.test(c.slice(0, 400))) c = c.replace(/^<svg/i, '<svg xmlns="http://www.w3.org/2000/svg"');
    return "data:image/svg+xml;charset=utf-8," + encodeURIComponent(c);
  }
  function previewCard(kind, lang, code, streaming) {
    const label = kind === "svg" ? "SVG image" : "Website";
    const stage = kind === "svg"
      ? `<img class="pv-svg" alt="SVG preview" src="${svgSrc(code)}">`
      : streaming ? `<div class="pv-wait">The preview opens when Stotle finishes writing</div>` : `<div class="pv-frame" data-h="1"></div>`;
    return `<div class="md-code md-prev" data-kind="${kind}" data-key="${kind}-${streaming ? 1 : 0}-${hash(code)}"><div class="md-code-bar"><span>${label}</span>` +
      `<span class="pv-tabs"><button data-pv="preview" class="on">Preview</button><button data-pv="code">Code</button></span>` +
      `<span class="pv-acts"><button class="pv-btn" data-pv="full" title="Full screen">${'<svg viewBox="0 0 24 24" width="15" height="15" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M4 9V4h5M20 9V4h-5M4 15v5h5M20 15v5h-5"/></svg>'}</button><button class="pv-btn" data-pv="dl" title="Download">${'<svg viewBox="0 0 24 24" width="15" height="15" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M12 4v11M7 10l5 5 5-5M5 20h14"/></svg>'}</button>` +
      `<button class="md-copy" data-copy="code" title="Copy code"></button></span></div>` +
      `<div class="pv-stage">${stage}</div><pre class="pv-code" hidden><code>${esc(code)}</code></pre></div>`;
  }

  function render(src, opts = {}) {
    const lines = (src || "").replace(/\r\n?/g, "\n").split("\n");
    let out = "";
    let i = 0;
    let para = [];
    const flush = () => {
      if (para.length) out += `<p>${inline(para.join("\n")).replace(/\n/g, "<br>")}</p>`;
      para = [];
    };
    while (i < lines.length) {
      const line = lines[i];
      const fence = line.match(/^\s*(```+|~~~+)\s*([\w+#.-]*)\s*$/);
      if (fence) {
        flush();
        const close = fence[1];
        const lang = fence[2] || "";
        const body = [];
        i++;
        while (i < lines.length && !lines[i].trim().startsWith(close)) body.push(lines[i++]);
        const open = i >= lines.length && opts.streaming;
        i++;
        const kind = open ? "" : previewKind(lang, body);
        if (kind) { out += previewCard(kind, lang, body.join("\n"), opts.streaming); continue; }
        const nl = body.length;
        out += `<div class="md-code${open ? " open" : ""}"><div class="md-code-bar"><span>${esc(lang || "code")}${open ? ` <em class="code-live">writing · ${nl} line${nl === 1 ? "" : "s"}</em>` : ""}</span><button class="md-copy" data-copy="code" title="Copy code"></button></div><pre><code>${esc(body.join("\n"))}</code></pre></div>`;
        continue;
      }
      const h = line.match(/^(#{1,6})\s+(.*?)\s*#*\s*$/);
      if (h) {
        flush();
        const lv = h[1].length;
        out += `<h${lv} class="md-h" data-level="${lv}">${inline(h[2])}<button class="md-sec" data-copy="section" title="Copy this section"></button></h${lv}>`;
        i++;
        continue;
      }
      if (/^\s*([-*_])(\s*\1){2,}\s*$/.test(line)) { flush(); out += "<hr>"; i++; continue; }
      if (/^\s*>/.test(line)) {
        flush();
        const q = [];
        while (i < lines.length && /^\s*>/.test(lines[i])) q.push(lines[i++].replace(/^\s*>\s?/, ""));
        out += `<blockquote>${render(q.join("\n"))}</blockquote>`;
        continue;
      }
      if (/^\s*\|.*\|\s*$/.test(line) && i + 1 < lines.length && /^\s*\|?\s*:?-{2,}:?\s*(\|\s*:?-{2,}:?\s*)*\|?\s*$/.test(lines[i + 1])) {
        flush();
        const t = [];
        while (i < lines.length && /^\s*\|.*\|?\s*$/.test(lines[i]) && lines[i].trim()) t.push(lines[i++]);
        out += table(t);
        continue;
      }
      if (/^\s*([-*+]|\d+[.)])\s+/.test(line)) {
        flush();
        const l = [];
        while (i < lines.length && (/^\s*([-*+]|\d+[.)])\s+/.test(lines[i]) || (/^\s{2,}\S/.test(lines[i]) && l.length))) l.push(lines[i++]);
        out += list(l);
        continue;
      }
      if (!line.trim()) { flush(); i++; continue; }
      para.push(line);
      i++;
    }
    flush();
    return media(out);
  }

  // Videos made by Stotle play inline; two or more pictures in a row become a swipeable carousel.
  function media(html) {
    html = html.replace(/<a href="(\/gen\/[^"]+\.(?:mp4|webm))"[^>]*>([^<]*)<\/a>/gi,
      (_, u, t) => `<video class="md-video" src="${u}" controls playsinline loop preload="metadata" title="${t}"></video>`);
    return html.replace(/(?:<p>(?:(?:\s|<br>)*<img class="md-img"[^>]*>)+(?:\s|<br>)*<\/p>\s*)+/g, (run) => {
      const imgs = run.match(/<img class="md-img"[^>]*>/g) || [];
      if (imgs.length < 2) return run;
      const n = imgs.length;
      return `<div class="md-carousel" data-n="${n}"><div class="mc-track">` +
        imgs.map((im, k) => `<figure class="mc-slide">${im}<figcaption>${k + 1} / ${n}</figcaption></figure>`).join("") +
        `</div><button class="mc-nav prev" aria-label="Previous">‹</button><button class="mc-nav next" aria-label="Next">›</button>` +
        `<div class="mc-dots">${imgs.map((_, k) => `<i${k ? "" : ' class="on"'}></i>`).join("")}</div></div>`;
    });
  }

  window.StotleMD = { render, escape: esc };
})();
