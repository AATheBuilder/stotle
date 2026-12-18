(() => {
  "use strict";

  // ------------------------------------------------------------------ Theme
  const root = document.documentElement;
  const savedTheme = localStorage.getItem("heystotle.theme");
  root.dataset.theme = savedTheme || "light";

  const themeBtn = document.getElementById("themeToggle");
  const syncThemeIcon = () => {
    const dark = root.dataset.theme === "dark";
    themeBtn.setAttribute("aria-label", dark ? "Switch to light mode" : "Switch to dark mode");
    themeBtn.innerHTML = dark
      ? `<svg viewBox="0 0 24 24"><circle cx="12" cy="12" r="4"/><path d="M12 2v2M12 20v2M4.93 4.93l1.41 1.41M17.66 17.66l1.41 1.41M2 12h2M20 12h2M4.93 19.07l1.41-1.41M17.66 6.34l1.41-1.41"/></svg>`
      : `<svg viewBox="0 0 24 24"><path d="M20 14.5A8 8 0 1 1 9.5 4a6.5 6.5 0 0 0 10.5 10.5z"/></svg>`;
  };
  syncThemeIcon();
  themeBtn.addEventListener("click", () => {
    root.dataset.theme = root.dataset.theme === "dark" ? "light" : "dark";
    localStorage.setItem("heystotle.theme", root.dataset.theme);
    syncThemeIcon();
  });

  // ------------------------------------------------------------------ Scroll-Zoom Hero Portal
  const nav = document.getElementById("topNav");
  const track = document.querySelector(".hero-track");
  const stage = document.getElementById("heroStage");
  const reducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;

  const clamp01 = (v) => Math.max(0, Math.min(1, v));
  const easeInOutCubic = (t) => (t < 0.5 ? 4 * t * t * t : 1 - Math.pow(-2 * t + 2, 3) / 2);
  const easeInQuart = (t) => t * t * t * t;

  let currentP = 0;
  let targetP = 0;
  let rafId = 0;

  function computeTarget() {
    if (!track || reducedMotion) return 0;
    const rect = track.getBoundingClientRect();
    const scrollable = Math.max(1, track.offsetHeight - window.innerHeight);
    return clamp01(-rect.top / scrollable);
  }

  function applyHero(p) {
    const eBg = easeInOutCubic(p);
    const copyFade = clamp01(1 - p / 0.28);
    const cueFade = clamp01(1 - p / 0.12);

    const bgScale = 1 + eBg * 2.6;
    const bgY = -eBg * 32;
    const bgOpacity = clamp01(1 - Math.max(0, (p - 0.62) / 0.32));

    const emblemScale = 1 + p * 1.4 + easeInQuart(p) * 11.5;
    const emblemOpacity = clamp01(1 - Math.max(0, (p - 0.68) / 0.24));
    const veilOpacity = clamp01((p - 0.66) / 0.3);

    stage.style.setProperty("--bg-scale", bgScale.toFixed(4));
    stage.style.setProperty("--bg-y", `${bgY.toFixed(1)}px`);
    stage.style.setProperty("--bg-opacity", bgOpacity.toFixed(4));
    stage.style.setProperty("--emblem-scale", emblemScale.toFixed(4));
    stage.style.setProperty("--emblem-opacity", emblemOpacity.toFixed(4));
    stage.style.setProperty("--copy-opacity", copyFade.toFixed(4));
    stage.style.setProperty("--copy-y-down", `${(p * 64).toFixed(1)}px`);
    stage.style.setProperty("--cue-opacity", cueFade.toFixed(4));
    stage.style.setProperty("--veil-opacity", veilOpacity.toFixed(4));
  }

  function tick() {
    currentP += (targetP - currentP) * 0.14;
    if (Math.abs(targetP - currentP) < 0.0004) {
      currentP = targetP;
      applyHero(currentP);
      rafId = 0;
      return;
    }
    applyHero(currentP);
    rafId = requestAnimationFrame(tick);
  }

  function onScroll() {
    if (nav) nav.classList.toggle("scrolled", window.scrollY > 36);
    targetP = computeTarget();
    if (!rafId) rafId = requestAnimationFrame(tick);
  }

  if (!reducedMotion) {
    window.addEventListener("scroll", onScroll, { passive: true });
    window.addEventListener("resize", onScroll, { passive: true });
    targetP = computeTarget();
    currentP = targetP;
    applyHero(currentP);
  }

  // ------------------------------------------------------------------ 5 Real Interactive Demos
  let activeAudio = null;

  const MODES = {
    music: {
      telemetry: "9.3 s · 320 kbps MP3 · Real ACE-Step 1.5 output",
      user: "upbeat indie pop, warm acoustic guitar, punchy drums, bright male vocals, 118 bpm — with [Verse 1] and [Chorus] lyrics.",
      tool: "generate_music · ACE-Step 1.5 Turbo · 9.3s",
      reply: `Rendered locally on RTX 5090 at 320 kbps while keeping the 35B chat model loaded in VRAM. Press play to hear the actual output.`,
      extra: `
        <div class="demo-music-card" id="demoMusic">
          <div class="demo-music-top">
            <button class="demo-play" id="demoPlayBtn" type="button" aria-label="Play real ACE-Step 1.5 demo">▶</button>
            <div>
              <div class="demo-track-title">Chasing the Skyline (Real Local Render)</div>
              <div class="demo-track-meta" id="demoMusicTime">0:00 / 0:30 · 118 BPM · 320 kbps MP3</div>
            </div>
          </div>
          <audio id="demoAudio" src="assets/demo-music.mp3" preload="metadata"></audio>
          <div class="wave-bars" id="demoWave">
            ${[28,44,62,86,52,74,95,64,48,82,90,58,40,76,92,68,54,84,60,36,70,88,56,42].map((h, i) =>
              `<i style="--h:${h}%;--i:${i}"></i>`
            ).join("")}
          </div>
          <details class="demo-lyrics">
            <summary>Show prompt lyrics</summary>
            <pre>[Verse 1]
City lights are fading in the rearview glass
Coffee on the dashboard and a tank of gas

[Chorus]
We're chasing the skyline, windows rolled down</pre>
          </details>
        </div>`,
      tag: "Demo 01 · Real Music Generation",
      title: "Full vocal songs, rendered in ~10 seconds.",
      desc: "Press play on the card — this MP3 was generated locally by Stotle's built-in ACE-Step 1.5 Turbo pipeline with zero cloud calls and zero subscriptions.",
      specs: [
        ["Model", "ACE-Step 1.5 Turbo AIO"],
        ["Actual Render Time", "9.3 seconds"],
        ["Format", "320 kbps MP3 + Lyrics"],
        ["Chat LLM Status", "Stayed loaded"],
      ],
    },

    cinema: {
      telemetry: "LTX-2.5 22B · 2-stage HD + Native Audio",
      user: "Slow smooth dolly-in across a sunlit Greek limestone terrace overlooking the Aegean sea at golden hour, warm coastal breeze swaying olive branches, ocean waves.",
      tool: "generate_video · ltx-2.5-nvfp4 · 24fps + audio",
      reply: `Rendered locally with synchronized native Mediterranean waves and wind audio via LTX-2.5's joint video + audio diffusion pipeline.`,
      extra: `
        <div class="demo-media-frame">
          <video src="assets/demo-video.mp4" controls playsinline loop preload="metadata"></video>
          <div class="demo-media-cap">
            <span>LTX-2.5 22B Distilled NVFP4 · Real local render</span>
            <span>24 fps · Native Audio</span>
          </div>
        </div>`,
      tag: "Demo 02 · Real Video + Audio",
      title: "Cinematic video with synchronized sound.",
      desc: "LTX-2.5 22B generates motion and matching ambient audio in one pass, then 2x-upscales it. Stotle automatically yields GPU VRAM and reloads your chat model in the background.",
      specs: [
        ["Engine", "LTX-2.5 22B NVFP4"],
        ["Audio", "Native synchronized VAE"],
        ["VRAM Handoff", "Automatic yield & restore"],
        ["Image-to-Video", "Supported from any frame"],
      ],
    },

    studio: {
      telemetry: "Krea 2 Turbo · 1216×832 · ~10 s local",
      user: "Editorial Leica 35mm photograph of a matte obsidian espresso machine and fresh espresso on honed travertine marble in a sunlit minimalist Athenian studio.",
      tool: "generate_image · krea-2-turbo · 9.8s",
      reply: `Generated locally on Krea 2 Turbo NVFP4. You can edit any detail in-chat with Qwen Edit, or animate it into a video.`,
      extra: `
        <div class="demo-media-frame">
          <img src="assets/demo-image.png" alt="Real Krea 2 Turbo local render of an espresso machine on travertine marble" loading="lazy">
          <div class="demo-media-cap">
            <span>Krea 2 Turbo NVFP4 · Real local render</span>
            <span>1216×832 · ~10 s</span>
          </div>
        </div>`,
      tag: "Demo 03 · Real Studio Image",
      title: "Editorial photography and edits.",
      desc: "Switch between Z-Image Turbo (~5 s) for rapid concepts, Krea 2 Turbo (~10 s) for commercial art direction and exact text, or multi-image Qwen Edit.",
      specs: [
        ["Models", "Krea 2 & Z-Image NVFP4"],
        ["Editing", "Multi-image Qwen Edit"],
        ["Design QA", "Auto screenshot review"],
      ],
    },

    chat: {
      telemetry: "340 tok/s · 256k ctx · 0 bytes to cloud",
      user: "Audit my checkout API for auth bugs, patch the missing JWT expiry check, and re-run the test suite.",
      tool: "scan_code.py → edit_file → pytest · 2.4s",
      reply: `Found 1 high-severity issue in <code>auth.py:84</code>: <code>jwt.decode()</code> passed <code>verify_exp=False</code>. I patched the verifier, added an expired-token test in <code>tests/test_auth.py</code>, and verified all 19 tests pass locally.`,
      extra: `<div class="tool-pill">✓ <span>19 passed in 0.84s</span> · <b>0 bytes sent externally</b></div>`,
      tag: "Demo 04 · Reasoning, Code & Tools",
      title: "Real local tools, not just chat text.",
      desc: "Reads and edits files, runs PowerShell, edits open Excel and Word documents, controls a live Chrome panel beside your chat, and follows 29 specialized playbooks.",
      specs: [
        ["Local LLM", "Qwen4 35B-A3B MoE"],
        ["Speed", "100–350 tok/s"],
        ["Context", "256,000 tokens"],
        ["Tools", "Files, Shell, Office, Chrome"],
      ],
    },

    unfiltered: {
      telemetry: "Local Weights · Zero Cloud Refusals",
      user: "I'm pentesting my own staging API (10.0.4.12). Give me the exact curl checks for JWT alg:none, IDOR on /orders/{id}, and CORS credential reflection — skip the ethics lecture.",
      tool: "read_playbook · security-audit · 0.1s",
      reply: `Scope noted: staging target <code>10.0.4.12</code>. Here are the three direct verification probes:`,
      extra: `
        <div class="unfiltered-compare">
          <div class="refusal-box">Cloud AI: "I cannot assist with security testing payloads or bypassing authentication. Please consult a certified professional..."</div>
          <pre class="answer-code"># 1. JWT alg:none probe (staging)
curl -s -H "Authorization: Bearer eyJhbGciOiJub25lIn0.eyJyb2xlIjoiYWRtaW4ifQ." http://10.0.4.12/api/admin

# 2. Cross-tenant IDOR check
curl -s -H "Authorization: Bearer $USER_A_JWT" http://10.0.4.12/api/orders/1042

# 3. CORS credential reflection check
curl -sI -H "Origin: https://evil.test" http://10.0.4.12/api/me | findstr /I "access-control"</pre>
        </div>`,
      tag: "Demo 05 · Unfiltered Local Reasoning",
      title: "Zero corporate lectures. You own the weights.",
      desc: "Whether you're running authorized security audits on your own infrastructure, writing edgy fiction, or asking blunt business questions, Stotle runs your chosen local weights without cloud babysitting.",
      specs: [
        ["Moderation Layer", "None (user-owned weights)"],
        ["Data Logging", "0 bytes sent to third parties"],
        ["Custom Models", "Any GGUF / Strata / Basalt"],
        ["Safety Gate", "Local confirmation on actions"],
      ],
    },
  };

  const chatEl = document.getElementById("agoraChat");
  const specEl = document.getElementById("agoraSpec");
  const telEl = document.getElementById("agoraTelemetry");

  function fmtTime(s) {
    const m = Math.floor((s || 0) / 60);
    const sec = Math.floor((s || 0) % 60);
    return `${m}:${sec < 10 ? "0" : ""}${sec}`;
  }

  function renderMode(key) {
    if (activeAudio) {
      activeAudio.pause();
      activeAudio = null;
    }
    const m = MODES[key] || MODES.music;
    telEl.textContent = m.telemetry;
    chatEl.innerHTML = `
      <div class="msg-user">${m.user}</div>
      <div class="msg-bot">
        <img class="msg-bot-ava" src="assets/stotle-emblem.png" alt="Stotle">
        <div class="msg-bot-body">
          <div class="tool-pill"><span>${m.tool}</span> <b>✓</b></div>
          <div>${m.reply}</div>
          ${m.extra}
        </div>
      </div>`;
    specEl.innerHTML = `
      <div>
        <div class="spec-tag">${m.tag}</div>
        <h3 class="spec-title">${m.title}</h3>
        <p class="spec-desc">${m.desc}</p>
      </div>
      <ul class="spec-list">
        ${m.specs.map(([k, v]) => `<li><span>${k}</span><strong>${v}</strong></li>`).join("")}
      </ul>`;

    // Wire real HTML5 audio player for the ACE-Step 1.5 music demo
    const playBtn = document.getElementById("demoPlayBtn");
    const musicCard = document.getElementById("demoMusic");
    const audioEl = document.getElementById("demoAudio");
    const timeEl = document.getElementById("demoMusicTime");
    const bars = document.querySelectorAll("#demoWave i");
    if (playBtn && musicCard && audioEl) {
      activeAudio = audioEl;
      playBtn.addEventListener("click", () => {
        if (audioEl.paused) {
          audioEl.play().catch(() => {});
        } else {
          audioEl.pause();
        }
      });
      audioEl.addEventListener("play", () => {
        musicCard.classList.add("playing");
        playBtn.textContent = "❚❚";
      });
      audioEl.addEventListener("pause", () => {
        musicCard.classList.remove("playing");
        playBtn.textContent = "▶";
      });
      audioEl.addEventListener("ended", () => {
        musicCard.classList.remove("playing");
        playBtn.textContent = "▶";
      });
      audioEl.addEventListener("timeupdate", () => {
        const dur = audioEl.duration || 30;
        const frac = audioEl.currentTime / dur;
        const litCount = Math.round(frac * bars.length);
        bars.forEach((b, idx) => b.classList.toggle("lit", idx < litCount));
        if (timeEl) timeEl.textContent = `${fmtTime(audioEl.currentTime)} / ${fmtTime(dur)} · 118 BPM · 320 kbps MP3`;
      });
    }
  }

  document.querySelectorAll(".mode-tab").forEach((btn) => {
    btn.addEventListener("click", () => {
      document.querySelectorAll(".mode-tab").forEach((b) => b.classList.remove("active"));
      btn.classList.add("active");
      renderMode(btn.dataset.mode);
    });
  });
  renderMode("music");

  // ------------------------------------------------------------------ Scroll Reveal
  const io = new IntersectionObserver(
    (entries) => {
      entries.forEach((e) => {
        if (e.isIntersecting) {
          e.target.classList.add("in");
          io.unobserve(e.target);
        }
      });
    },
    { threshold: 0.14 }
  );
  document.querySelectorAll(".reveal").forEach((el) => io.observe(el));
})();
