// Stotle web app. Plain JavaScript, no build step.
(() => {
  "use strict";
  const $ = (s, r = document) => r.querySelector(s);
  const $$ = (s, r = document) => [...r.querySelectorAll(s)];
  const md = window.StotleMD;
  const uid = () => Math.random().toString(36).slice(2, 10) + Date.now().toString(36).slice(-4);
  const esc = md.escape;
  const icon = (n, cls = "ic") => `<svg class="${cls}"><use href="#i-${n}"/></svg>`;
  const isDark = () => document.documentElement.dataset.theme === "dark";
  const avaUrl = (sz = 96) => (isDark() ? `/brand/avatar-dark-${sz}.png?v=4` : `/brand/avatar-${sz}.png?v=2`);

  const UI = Object.assign({ theme: "system", side: innerWidth >= 860, imgModel: "z-image-turbo", imgSize: "1024x1024", vidModel: "ltx-2.5-nvfp4", vidSecs: 5, vidSize: "16:9", musSecs: 60, musStyle: "vocals", musSmart: true, smooth: false, face: null, space: "chat" },
    JSON.parse(localStorage.getItem("stotle.ui") || "{}"));
  const saveUI = () => localStorage.setItem("stotle.ui", JSON.stringify(UI));
  // A local add-on script (web/addons.js, if this PC has one) can register extra modes and models here.
  const AD = window.StotleAddons || {};

  const S = {
    chats: [], chat: null, settings: {}, tools: {}, mode: "chat", attachments: [], busy: false, stop: false,
    jobId: null, pendingAsk: null, engine: { state: "stopped" }, search: "",
  };

  // ------------------------------------------------------------------ api
  async function api(path, opts = {}) {
    const o = { method: opts.method || "GET", headers: {} };
    if (opts.body !== undefined) { o.body = JSON.stringify(opts.body); o.headers["Content-Type"] = "application/json"; }
    const r = await fetch(path, o);
    const ct = r.headers.get("Content-Type") || "";
    const data = ct.includes("json") ? await r.json() : await r.text();
    if (!r.ok) throw new Error((data && (data.error?.message || data.error)) || `HTTP ${r.status}`);
    return data;
  }
  const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

  // one toast at a time: a new one replaces the last (so "working…" turns into "done")
  let toastEl = null, toastTimer = 0;
  function toast(text, ms = 2200) {
    text = String(text || "");
    const m = text.match(/^(.*?)\s*\(([^()]+)\)$/);      // "Main line (detail)" -> two lines
    const main = m ? m[1] : text, sub = m ? m[2] : "";
    const busy = /…$|\.\.\.$/.test(main);
    const bad = /could not|couldn't|not available|lost|didn't catch|too big|cannot|failed|error/i.test(main);
    const wrap = $(".composer-wrap");
    const bottom = (wrap ? wrap.getBoundingClientRect().height : 100) + 12;
    if (toastEl) { toastEl.remove(); clearTimeout(toastTimer); }
    const t = document.createElement("div");
    t.className = "toast" + (busy ? " busy" : "") + (bad ? " bad" : "");
    t.setAttribute("role", "status");
    t.style.bottom = bottom + "px";
    t.innerHTML = `<i class="toast-dot"></i><span class="toast-txt"><b></b>${sub ? "<small></small>" : ""}</span>`;
    t.querySelector("b").textContent = main;
    if (sub) t.querySelector("small").textContent = sub.charAt(0).toUpperCase() + sub.slice(1);
    document.body.appendChild(t);
    toastEl = t;
    toastTimer = setTimeout(() => {
      t.classList.add("out");
      setTimeout(() => { t.remove(); if (toastEl === t) toastEl = null; }, 260);
    }, ms);
  }

  async function copyText(text) {
    try { await navigator.clipboard.writeText(text); return true; } catch {}
    const ta = document.createElement("textarea");
    ta.value = text; ta.style.position = "fixed"; ta.style.opacity = "0";
    document.body.appendChild(ta); ta.select();
    let ok = false; try { ok = document.execCommand("copy"); } catch {}
    ta.remove(); return ok;
  }

  // ------------------------------------------------------------------ theme & sidebar
  function applyTheme() {
    const dark = UI.theme === "dark" || (UI.theme === "system" && matchMedia("(prefers-color-scheme: dark)").matches);
    document.documentElement.dataset.theme = dark ? "dark" : "light";
    $('meta[name="theme-color"]').content = dark ? "#0f0e15" : "#f5f4fa";
    $$("img[data-ava]").forEach((img) => { img.src = avaUrl(+img.dataset.ava || 96); });
  }
  matchMedia("(prefers-color-scheme: dark)").addEventListener("change", applyTheme);
  const narrow = () => innerWidth < 860;
  function setSide(open) {
    document.body.classList.toggle("side-closed", !open);
    if (!narrow()) { UI.side = open; saveUI(); }
  }
  $("#closeSide").onclick = () => setSide(false);
  $("#openSide").onclick = () => setSide(true);
  $("#scrim").onclick = () => setSide(false);

  // ------------------------------------------------------------------ chats list
  function groupLabel(ts) {
    const d = new Date(ts * 1000), now = new Date();
    const day = (x) => new Date(x.getFullYear(), x.getMonth(), x.getDate()).getTime();
    const diff = (day(now) - day(d)) / 86400000;
    if (diff < 1) return "Today";
    if (diff < 2) return "Yesterday";
    if (diff < 7) return "Previous 7 days";
    if (diff < 30) return "Previous 30 days";
    return d.toLocaleString(undefined, { month: "long", year: "numeric" });
  }
  S.projects = []; S.project = null;
  const projName = (id) => (S.projects.find((p) => p.id === id) || {}).name;
  function renderProjects() {
    const box = $("#projBox");
    if (S.project) {
      const p = S.projects.find((x) => x.id === S.project);
      box.innerHTML = `<button class="proj-back" data-pact="all">‹ All chats</button>
        <div class="proj-head">${icon("folder", "ic sm")}<b>${esc(p ? p.name : "Project")}</b><button class="icon-btn" data-pact="edit" title="Project instructions and memory">${icon("gear", "ic sm")}</button></div>`;
      return;
    }
    box.innerHTML = `<div class="chat-group proj-title">Projects<button class="icon-btn" data-pact="new" title="New project">${icon("plus", "ic sm")}</button></div>` +
      (S.projects.map((p) => `<div class="proj-item" data-pid="${p.id}">${icon("folder", "ic sm")}<span>${esc(p.name)}</span><em>${p.chats || ""}</em></div>`).join("") ||
       `<div class="proj-empty">Group chats that share instructions and memory.</div>`);
  }
  async function loadProjects() { try { S.projects = await api("/api/projects"); } catch { S.projects = []; } if (S.project && !S.projects.some((p) => p.id === S.project)) S.project = null; renderProjects(); }
  function enterProject(pid) {
    S.project = pid; renderProjects(); renderList();
    if (S.chat && S.chat.project !== pid) newChat(); else if (!S.chat) renderThread();
  }
  $("#projBox").addEventListener("click", async (e) => {
    const act = e.target.closest("[data-pact]")?.dataset.pact;
    if (act === "all") { S.project = null; renderProjects(); renderList(); if (!S.chat) renderThread(); return; }
    if (act === "edit") return openProject(S.project);
    if (act === "new") {
      const name = prompt("Project name");
      if (!name || !name.trim()) return;
      const p = await api("/api/projects", { method: "POST", body: { name: name.trim() } });
      await loadProjects(); enterProject(p.id); openProject(p.id);
      return;
    }
    const row = e.target.closest(".proj-item");
    if (row) enterProject(row.dataset.pid);
  });
  async function openProject(pid) {
    if (narrow()) setSide(false);
    const p = await api(`/api/projects/${pid}`);
    const wrap = document.createElement("div");
    wrap.className = "sheet-wrap";
    let notes = [...(p.notes || [])];
    const notesHTML = () => notes.length ? notes.map((n, i) => `<div class="note-row"><span>${esc(n)}</span><button class="icon-btn" data-rmn="${i}" title="Remove">${icon("x", "ic sm")}</button></div>`).join("")
      : '<small style="color:var(--ink-3)">Nothing yet. When you ask Stotle to remember something in this project, it appears here.</small>';
    wrap.innerHTML = `<div class="sheet">
      <header><h2>Project</h2><button class="icon-btn" data-close>${icon("x")}</button></header>
      <h3>Name</h3><input type="text" id="pName" class="wide" value="${esc(p.name || "")}">
      <h3>Instructions</h3>
      <textarea id="pInstr" placeholder="How Stotle should work in this project. For example: we're building a website for my bakery; keep answers short; use British English.">${esc(p.instructions || "")}</textarea>
      <h3>Project memory</h3>
      <textarea id="pMem" placeholder="Facts every chat in this project should know: names, goals, links, decisions.">${esc(p.memory || "")}</textarea>
      <h3>Notes Stotle saved</h3><div id="pNotes">${notesHTML()}</div>
      <div class="row-btns"><button class="btn danger" id="pDel">Delete project</button><span style="flex:1"></span><button class="btn" data-close>Cancel</button><button class="btn primary" id="pSave">Save</button></div>
    </div>`;
    document.body.appendChild(wrap);
    const close = () => wrap.remove();
    wrap.addEventListener("click", (e) => {
      if (e.target === wrap || e.target.closest("[data-close]")) return close();
      const rm = e.target.closest("[data-rmn]");
      if (rm) { notes.splice(+rm.dataset.rmn, 1); $("#pNotes", wrap).innerHTML = notesHTML(); }
    });
    $("#pSave", wrap).onclick = async () => {
      await api(`/api/projects/${pid}`, { method: "PUT", body: { name: $("#pName", wrap).value, instructions: $("#pInstr", wrap).value, memory: $("#pMem", wrap).value, notes } });
      close(); await loadProjects(); if (S.chat) renderThread(); toast("Project saved");
    };
    $("#pDel", wrap).onclick = async () => {
      if (!confirm(`Delete the project "${p.name}"? Its chats are kept and move back to All chats.`)) return;
      await api(`/api/projects/${pid}`, { method: "DELETE" });
      close(); S.project = null; if (S.chat && S.chat.project === pid) delete S.chat.project;
      await loadProjects(); await loadList(); if (S.chat) renderThread(); toast("Project deleted");
    };
  }
  async function setChatProject(ids, pid) {
    for (const id of ids) {
      const c = await api(`/api/chats/${id}`);
      c.project = pid || null;
      await api(`/api/chats/${id}`, { method: "PUT", body: c });
      if (S.chat && S.chat.id === id) { S.chat.project = c.project; renderThread(); }
    }
    selStop();
    await loadProjects(); await loadList();
    const n = ids.length === 1 ? "" : `${ids.length} chats `;
    toast(pid ? `${n ? n + "moved" : "Moved"} to ${projName(pid)}` : `${n ? n + "removed" : "Removed"} from project`);
  }
  // Drag a chat (or, while selecting, all the selected chats) onto a project; inside a project, onto "All chats" to take it out.
  {
    const box = $("#projBox"), list = $("#chatList");
    let dragging = null;
    const target = (e) => dragging && e.target.closest?.(".proj-item, .proj-back");
    const clear = () => $$(".drop-on", box).forEach((x) => x.classList.toggle("drop-on", false));
    list.addEventListener("dragstart", (e) => {
      const row = e.target.closest?.(".chat-item");
      if (!row) return;
      const id = row.dataset.id;
      dragging = SEL.on && SEL.ids.has(id) ? [...SEL.ids] : [id];
      e.dataTransfer.effectAllowed = "move";
      e.dataTransfer.setData("text/plain", row.querySelector("span")?.textContent || "Chat");
      row.classList.add("dragging");
      document.body.classList.add("chat-dragging");
    });
    list.addEventListener("dragend", () => {
      dragging = null; clear();
      $$(".chat-item.dragging", list).forEach((x) => x.classList.toggle("dragging", false));
      document.body.classList.toggle("chat-dragging", false);
    });
    box.addEventListener("dragover", (e) => {
      const t = target(e);
      if (!t) return;
      e.preventDefault(); e.dataTransfer.dropEffect = "move";
      if (!t.classList.contains("drop-on")) { clear(); t.classList.add("drop-on"); }
    });
    box.addEventListener("dragleave", (e) => { if (!box.contains(e.relatedTarget)) clear(); });
    box.addEventListener("drop", async (e) => {
      const t = target(e);
      if (!t) return;
      e.preventDefault();
      const ids = dragging, pid = t.classList.contains("proj-back") ? "" : t.dataset.pid;
      dragging = null; clear();
      const cur = (id) => (S.chats.find((c) => c.id === id) || {}).project || "";
      const todo = ids.filter((id) => cur(id) !== pid);
      if (todo.length) await setChatProject(todo, pid);
    });
  }
  function moveToProject(id) {
    const wrap = document.createElement("div");
    wrap.className = "sheet-wrap";
    const cur = (S.chats.find((c) => c.id === id) || {}).project || "";
    wrap.innerHTML = `<div class="sheet" style="width:min(420px,100%)"><header><h2>Move to project</h2><button class="icon-btn" data-close>${icon("x")}</button></header>
      <div class="move-list">${S.projects.map((p) => `<button class="proj-item${p.id === cur ? " on" : ""}" data-to="${p.id}">${icon("folder", "ic sm")}<span>${esc(p.name)}</span></button>`).join("")}
      ${cur ? `<button class="proj-item" data-to="">${icon("x", "ic sm")}<span>Remove from project</span></button>` : ""}
      ${S.projects.length ? "" : '<small style="color:var(--ink-3)">No projects yet: make one with + next to Projects.</small>'}</div></div>`;
    document.body.appendChild(wrap);
    wrap.addEventListener("click", async (e) => {
      if (e.target === wrap || e.target.closest("[data-close]")) return wrap.remove();
      const b = e.target.closest("[data-to]");
      if (!b) return;
      wrap.remove();
      await setChatProject([id], b.dataset.to);
    });
  }
  const SEL = { on: false, ids: new Set(), skipClick: false };
  function renderList() {
    const q = S.search.trim().toLowerCase();
    const items = S.chats.filter((c) => (!q || (c.title || "").toLowerCase().includes(q)) && (S.project ? c.project === S.project : (q || !(c.project && projName(c.project)))) && (c.space || "chat") === UI.space);   // a chat in a project lives in that project's list; a search still finds it
    let h = "", last = "";
    for (const c of items) {
      const g = c.pinned ? "Pinned" : groupLabel(c.updated);
      if (g !== last) { h += `<div class="chat-group">${g}</div>`; last = g; }
      h += `<div class="chat-item${S.chat && S.chat.id === c.id ? " on" : ""}${SEL.ids.has(c.id) ? " sel" : ""}" data-id="${c.id}" draggable="true">
        <i class="sel-box"></i>${c.pinned ? '<i class="pin-dot"></i>' : ""}<span>${esc(c.title || "New chat")}</span>${!S.project && c.project && projName(c.project) ? `<em class="ptag">${esc(projName(c.project))}</em>` : ""}
        <div class="row-acts"><button data-act="move" title="Move to project">${icon("folder", "ic sm")}</button><button data-act="pin" title="${c.pinned ? "Unpin" : "Pin"}">${icon("pin", "ic sm")}</button>
        <button data-act="del" title="Delete">${icon("trash", "ic sm")}</button></div></div>`;
    }
    if (!items.length) h = `<div class="list-empty">${q ? "No chats match." : S.project ? "No chats in this project yet. Start one with New chat." : SPACES[UI.space].empty}</div>`;
    $("#chatList").innerHTML = h;
  }
  async function loadList() {
    try { S.chats = await api("/api/chats"); } catch { S.chats = []; }
    renderList();
  }
  // Quick delete: hold a chat to start selecting, tap others to add or remove them, then Delete.
  function selRender() {
    document.body.classList.toggle("selecting", SEL.on);
    $("#selBar").hidden = !SEL.on;
    $("#selCount").textContent = `${SEL.ids.size} selected`;
    $("#selDelete").disabled = !SEL.ids.size;
    $$("#chatList .chat-item").forEach((r) => r.classList.toggle("sel", SEL.ids.has(r.dataset.id)));
  }
  function selStart(id) { SEL.on = true; SEL.ids = new Set([id]); selRender(); }
  function selStop() { if (!SEL.on) return; SEL.on = false; SEL.ids = new Set(); selRender(); }
  function selToggle(id) {
    if (SEL.ids.has(id)) SEL.ids.delete(id); else SEL.ids.add(id);
    if (!SEL.ids.size) return selStop();
    selRender();
  }
  async function deleteChats(body, count) {
    const r = await api("/api/chats/delete", { method: "POST", body });
    selStop();
    await loadList(); loadProjects();
    if (S.chat && !S.chats.some((c) => c.id === S.chat.id) && S.chat.messages.length) newChat();
    toast(`${r.deleted} chat${r.deleted === 1 ? "" : "s"} deleted` + (r.skipped ? ` · ${r.skipped} kept (Stotle is still answering there)` : ""));
    return r;
  }
  $("#selCancel").onclick = selStop;
  $("#selAll").onclick = () => { $$("#chatList .chat-item").forEach((r) => SEL.ids.add(r.dataset.id)); selRender(); };
  $("#selDelete").onclick = async () => {
    const n = SEL.ids.size;
    if (!n || !confirm(`Delete ${n} chat${n === 1 ? "" : "s"}? This cannot be undone.`)) return;
    await deleteChats({ ids: [...SEL.ids] }, n);
  };
  document.addEventListener("keydown", (e) => { if (e.key === "Escape" && SEL.on) selStop(); });
  {
    const list = $("#chatList");
    let timer = null, sx = 0, sy = 0;
    const cancel = () => { clearTimeout(timer); timer = null; };
    list.addEventListener("pointerdown", (e) => {
      const row = e.target.closest(".chat-item");
      if (!row || SEL.on || e.target.closest(".row-acts") || (e.pointerType === "mouse" && e.button !== 0)) return;
      sx = e.clientX; sy = e.clientY;
      cancel();
      timer = setTimeout(() => {
        timer = null; SEL.skipClick = true;          // the release of this hold must not open the chat or unselect it
        setTimeout(() => (SEL.skipClick = false), 700);
        try { navigator.vibrate && navigator.vibrate(12); } catch {}
        selStart(row.dataset.id);
      }, 450);
    });
    list.addEventListener("pointermove", (e) => { if (timer && Math.hypot(e.clientX - sx, e.clientY - sy) > 8) cancel(); });
    ["pointerup", "pointercancel", "pointerleave", "scroll"].forEach((ev) => list.addEventListener(ev, cancel, { passive: true }));
    list.addEventListener("dragstart", cancel);
    list.addEventListener("contextmenu", (e) => { if (SEL.on || timer || SEL.skipClick) e.preventDefault(); });
  }
  $("#chatList").addEventListener("click", async (e) => {
    const row = e.target.closest(".chat-item");
    if (!row) return;
    const id = row.dataset.id;
    if (SEL.skipClick) { SEL.skipClick = false; return; }
    if (SEL.on) return selToggle(id);
    const act = e.target.closest("button")?.dataset.act;
    if (act === "del") {
      if (!confirm("Delete this chat?")) return;
      await api(`/api/chats/${id}`, { method: "DELETE" });
      if (S.chat && S.chat.id === id) newChat();
      return loadList();
    }
    if (act === "move") return moveToProject(id);
    if (act === "pin") {
      const c = await api(`/api/chats/${id}`);
      c.pinned = !c.pinned;
      await api(`/api/chats/${id}`, { method: "PUT", body: c });
      if (S.chat && S.chat.id === id) S.chat.pinned = c.pinned;
      return loadList();
    }
    openChat(id);
    if (narrow()) setSide(false);
  });
  $("#search").oninput = (e) => { S.search = e.target.value; renderList(); };
  document.addEventListener("click", (e) => { const b = e.target.closest(".proj-line"); if (b) openProject(b.dataset.proj); });

  // ------------------------------------------------------------------ open / new / save
  function newChat() {
    if (S.busy) stopAll();
    S.chat = null;
    history.replaceState(null, "", "/");
    renderThread(); renderList(); setTitle();
    $("#input").focus();
  }
  $("#newChat").onclick = $("#newChatTop").onclick = () => { newChat(); if (narrow()) setSide(false); };

  async function openChat(id) {
    if (S.runId) detachRun(); else if (S.busy) stopAll();
    try { S.chat = await api(`/api/chats/${id}`); } catch { toast("That chat could not be opened"); return newChat(); }
    history.replaceState(null, "", `/#${id}`);
    setSpace(S.chat.space || "chat", true);
    renderThread(true); renderList(); setTitle();
    resumeIfStreaming();
  }
  function setTitle() {
    const t = (S.chat && S.chat.title) || "New chat";
    $("#chatTitle").textContent = t;
    document.title = S.chat ? `${t} · Stotle` : "Stotle";
    $("#contChat").hidden = !(S.chat && S.chat.messages && S.chat.messages.length);
  }
  $("#contChat").onclick = async () => {
    if (!S.chat || S.busy) { if (S.busy) toast("Wait for the reply to finish first"); return; }
    const b = $("#contChat");
    if (b.classList.contains("working")) return;
    b.classList.add("working");
    toast("Carrying this chat forward… (up to a minute for long chats)", 90000);
    try {
      await saveChat();
      const r = await api(`/api/chats/${S.chat.id}/continue`, { method: "POST", body: {} });
      if (r.error) throw new Error(r.error);
      await loadList();
      await openChat(r.id);
      toast(r.verbatim ? "New chat started with the whole earlier chat carried over" : "New chat started with a summary of the earlier chat");
    } catch (e) { toast((e && e.message) || "Could not continue this chat"); }
    b.classList.remove("working");
  };
  function summaryHTML(label, text, cls) {
    return `<details class="carry ${cls}"><summary>${icon("fwd", "ic sm")}<span>${label}</span><em>View</em></summary><div class="md">${md.render(text || "")}</div></details>`;
  }
  function projectLine() {
    const pid = S.chat ? S.chat.project : S.project;
    const n = pid && projName(pid);
    return n ? `<button class="proj-line" data-proj="${pid}">${icon("folder", "ic sm")}<span>Project · <b>${esc(n)}</b></span><em>Instructions and memory</em></button>` : "";
  }
  function carriedHTML() {
    const c = S.chat && S.chat.carried;
    if (!c) return projectLine();
    return projectLine() + carriedInner(c);
  }
  function carriedInner(c) {
    return summaryHTML(`Continued from “${esc(c.title || "earlier chat")}”${c.verbatim ? " (whole chat carried over)" : " (summary carried over)"}`, c.summary, "carried");
  }
  let saveChain = Promise.resolve();
  function saveChat() {
    if (!S.chat) return Promise.resolve();
    const snapshot = JSON.parse(JSON.stringify(S.chat));
    saveChain = saveChain.then(() => api(`/api/chats/${snapshot.id}`, { method: "PUT", body: snapshot })
      .then((r) => { if (r.title && S.chat && S.chat.id === snapshot.id && r.title !== S.chat.title) { S.chat.title = r.title; setTitle(); } })
      .catch(() => {}));
    return saveChain;
  }
  async function refreshTitleSoon(id) {
    for (let i = 0; i < 6; i++) {
      await sleep(1500);
      const c = S.chats.find((x) => x.id === id);
      await loadList();
      const n = S.chats.find((x) => x.id === id);
      if (n && n.title && n.title !== "New chat") {
        if (S.chat && S.chat.id === id) { S.chat.title = n.title; setTitle(); }
        return;
      }
      if (c && c.title && c.title !== "New chat") return;
    }
  }
  $("#chatTitle").onclick = async () => {
    if (!S.chat) return;
    const t = prompt("Rename chat", S.chat.title || "");
    if (t === null) return;
    S.chat.title = t.trim() || "New chat";
    setTitle(); await saveChat(); loadList();
  };

  // ------------------------------------------------------------------ rendering
  const thread = $("#thread"), inner = $("#threadInner");
  let stick = true;
  thread.addEventListener("scroll", () => {
    stick = thread.scrollHeight - thread.scrollTop - thread.clientHeight < 80;
    $("#jump").classList.toggle("hidden", stick);
  });
  $("#jump").onclick = () => { thread.scrollTop = thread.scrollHeight; };
  const toBottom = (force) => { if (force || stick) thread.scrollTop = thread.scrollHeight; };

  const SUGGEST = [
    ["bulb", "Explain an idea", "simply, like a great teacher", "Explain how vaccines train the immune system, simply and clearly."],
    ["image", "Create a picture", "of anything you can imagine", "Create a picture of a cozy reading nook in a treehouse at golden hour."],
    ["code", "Help me code", "write, fix or review", "Write a Python script that renames all photos in a folder by the date they were taken."],
    ["folder", "Look at my files", "find, read and tidy up", "What are the biggest files in my Downloads folder?"],
  ];
  // The sidebar tabs. Each is its own list of chats; a chat started under a tab keeps it, and the server gives the
  // model that tab's playbook and standing instruction (see SPACES in stotle_server.py).
  const SPACES = {
    chat: { empty: "Your chats will appear here.", place: "Ask Stotle anything", suggest: SUGGEST },
    browser: { title: "Browser Use", sub: "Tell me what to do on the web. I work in my own browser, here beside the chat, and you can step in at any time.",
      note: "My browser has its own profile, not your logins. I never type passwords or card numbers and never press pay: you finish those steps in the panel.",
      empty: "Browser tasks will appear here.", place: "What should I do on the web?",
      suggest: [
        ["search", "Look something up", "click through a site for the answer", "Go to wikipedia.org, find the article on the Antikythera mechanism and tell me when and where it was found."],
        ["clock", "Check opening times", "or availability on a site", "Find the opening hours of the British Museum for this weekend on its website."],
        ["cols", "Compare on a site", "plans, prices or specs", "Open python.org and tell me the latest stable Python version and its release date."],
        ["edit", "Fill in a form", "I stop before anything is sent", "Open https://httpbin.org/forms/post and fill in a sample pizza order for Ada, but do not submit it."],
      ] },
    screen: { title: "Screen Use", sub: "Tell me what to do on your PC. I look at a window, then click, type and press keys in it for you.",
      empty: "Screen tasks will appear here.", place: "What should I do on your PC?",
      suggest: [
        ["calc", "Try it out", "a safe first test in Calculator", "Open Calculator and work out 12 × 7 on screen."],
        ["window", "What's open?", "list my windows", "List the windows I have open right now."],
        ["gear", "Change a setting", "in Windows or an app", "Open Windows Settings and show me the display scaling options, but don't change anything."],
        ["file", "Write it down", "type into an app for me", "Open Notepad and type a short packing list for a weekend trip."],
      ] },
  };
  const DESK = { stop_key: null };
  function setSpace(sp, keepChat) {
    if (!SPACES[sp]) sp = "chat";
    const changed = UI.space !== sp;
    if (changed) selStop();
    UI.space = sp; saveUI();
    document.body.dataset.space = sp;
    $$("#spaceTabs button").forEach((b) => { b.classList.toggle("on", b.dataset.space === sp); b.setAttribute("aria-selected", b.dataset.space === sp); });
    if (sp !== "chat" && S.mode !== "chat") setMode("chat");
    $("#input").placeholder = placeholderFor(S.mode);
    if (sp === "browser" && changed && !narrow()) bpSet(true);          // watch Stotle work
    if (sp === "screen" && DESK.stop_key === null) api("/api/desktop/status").then((r) => { DESK.stop_key = r.stop_key || ""; if (!S.chat && UI.space === "screen") renderThread(); }).catch(() => {});
    if (keepChat) return;
    if (S.chat && (S.chat.space || "chat") !== sp) return newChat();
    renderList(); if (!S.chat) renderThread();
  }
  function heroHTML() {
    const hr = new Date().getHours();
    const greet = hr < 5 ? "Up late?" : hr < 12 ? "Good morning." : hr < 18 ? "Good afternoon." : "Good evening.";
    const sp = SPACES[UI.space] || SPACES.chat;
    const note = UI.space === "screen"
      ? `I ask before anything that sends, saves or deletes, and I never type passwords. Stop me at any moment with ${DESK.stop_key ? `<kbd>${esc(DESK.stop_key)}</kbd>` : "the stop key"}, or by throwing the mouse into the top-left corner of the screen.`
      : sp.note;
    return `<div class="hero"><div class="orb"><img src="${avaUrl(256)}" data-ava="256" alt=""></div>
      <h1>${sp.title || greet}</h1><p>${sp.sub || "I'm Stotle. What shall we think about?"}</p>${note ? `<div class="space-note">${note}</div>` : ""}
      <div class="suggest">${sp.suggest.map((s, i) => `<button data-i="${i}"><span class="em">${icon(s[0], "ic sm")}</span><span><b>${s[1]}</b><small>${s[2]}</small></span></button>`).join("")}</div></div>`;
  }

  // group: each user message starts a turn; assistant + tool messages follow
  function turnsOf(msgs) {
    const turns = [];
    let cur = null;
    for (const m of msgs) {
      if (m.role === "user" && m.via !== "check") { cur = { user: m, bot: [] }; turns.push(cur); }   // the work-check note stays inside the reply
      else { if (!cur) { cur = { user: null, bot: [] }; turns.push(cur); } cur.bot.push(m); }
    }
    return turns;
  }

  const TOOL_META = {
    read_file: ["file", "Read file", (a) => a.path],
    write_file: ["file", "Write file", (a) => a.path],
    edit_file: ["edit", "Edit file", (a) => a.path],
    list_files: ["search", "List files", (a) => `${a.path || "."} ${a.pattern || ""}`],
    search_files: ["search", "Search files", (a) => `${a.pattern} ${a.path ? "in " + a.path : ""}`],
    run_command: ["term", "Run command", (a) => a.description || a.command],
    web_search: ["globe", "Search the web", (a) => a.query],
    fetch_url: ["globe", "Read web page", (a) => a.url],
    mail_inbox: ["globe", "Check mailbox", (a) => a.query || "newest messages"],
    mail_read: ["globe", "Read email", (a) => a.id],
    mail_send: ["globe", "Send email", (a) => `${a.to || "reply"} · ${a.subject || ""}`],
    generate_image: ["image", "Create picture", (a) => a.prompt],
    generate_video: ["video", "Create video", (a) => a.prompt],
    generate_music: ["music", "Create music", (a) => a.title || a.prompt],
    edit_image: ["image", "Edit picture", (a) => a.prompt],
    ...(AD.toolLabels || {}),
    read_playbook: ["file", "Open playbook", (a) => a.section ? `${a.name} / ${a.section}` : a.name],
    learn: ["brain", "Learned", (a) => `${a.playbook}: ${a.rule}`],
    remember: ["brain", "Remember", (a) => a.fact],
    browser: ["globe", "Browser", (a) => a.action === "open" ? a.url : a.action],
    browser_act: ["globe", "Browser", (a) => a.description || `${a.action} ${a.ref || a.key || ""}`],
    look_at_screen: ["image", "Look at screen", (a) => a.reason || "screenshot of your screen"],
    desktop: ["image", "Your screen", (a) => a.action === "windows" ? "list open windows" : `${a.action || "look"} ${a.window || (a.screen ? "screen " + a.screen : "")}`],
    desktop_act: ["gear", "Work your screen", (a) => a.description || `${a.action} ${a.ref || a.key || ""}`],
    office_read: ["file", "Read Office", (a) => `${a.app} ${a.action} ${a.file || ""} ${a.range || ""}`],
    office_edit: ["edit", "Change Office", (a) => `${a.app} ${a.action} ${a.file || ""} ${a.range || a.find || ""}`],
    schedule_task: ["gear", "Schedule", (a) => `${a.action} ${a.name || ""}`],
    watch_folder: ["folder", "Watch folder", (a) => `${a.action} ${a.name || a.path || ""}`],
    delegate: ["search", "Helper", (a) => a.title || a.task],
    search_my_files: ["search", "Search my files", (a) => a.action && a.action !== "search" ? `${a.action.replace("_", " ")} ${a.folder || ""}` : a.query],
  };
  const parseArgs = (s) => { try { return typeof s === "string" ? JSON.parse(s || "{}") : s || {}; } catch { return {}; } };

  function mediaHTML(media) {
    if (!media || !media.length) return "";
    return `<div class="media-grid">${media.map((x) => {
      if (x.type === "video") {
        return `<video src="${esc(x.url)}" controls playsinline loop preload="metadata"></video>`;
      }
      if (x.type === "audio") {
        const title = (x.title || "").trim() || (x.prompt || "Generated track").split(/[,\n]/)[0].trim().slice(0, 60);
        const meta = [];
        if (x.duration) meta.push(`${Math.round(x.duration)} s`);
        if (x.bpm) meta.push(`${x.bpm} BPM`);
        if (x.keyscale) meta.push(x.keyscale);
        if (x.instrumental) meta.push("Instrumental");
        const sp = x.smart_produce || null;
        const qc = x.audio_qc || null;
        const styleSub = (sp?.enhanced_tags || x.prompt || "").trim();
        const lyr = (x.lyrics || "").trim();
        const showLyrics = lyr && !/^\[instrumental\]$/i.test(lyr);
        const fname = (title.toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "") || "stotle-track") + ".mp3";
        const fb = x.feedback || "";
        const gid = x.gen_id || "";
        const fbBtns = gid ? `<span class="music-fb">
            <button class="icon-btn${fb === "up" ? " on" : ""}" data-mfb="up" data-gid="${esc(gid)}" title="Good track — learn this style">👍</button>
            <button class="icon-btn${fb === "down" ? " on" : ""}" data-mfb="down" data-gid="${esc(gid)}" title="Needs work">👎</button>
          </span>` : "";
        const specSummary = sp?.enabled ? `Smart Produce${qc?.quality_score ? ` · QC ${qc.quality_score}` : ""}` : `Prompt & settings${qc?.quality_score ? ` · QC ${qc.quality_score}` : ""}`;
        const specDetail = `<details class="music-spec"><summary>${esc(specSummary)}</summary>
          <div class="music-spec-body">
            ${sp?.producer_notes ? `<div class="ms-note">${esc(sp.producer_notes)}</div>` : ""}
            ${qc?.polish_actions?.length ? `<div class="ms-qc">Polish: ${esc(qc.polish_actions.join(", "))}</div>` : ""}
            <label>Tags<textarea class="ms-tags" rows="2">${esc(styleSub)}</textarea></label>
            <div class="ms-grid">
              <label>BPM<input class="ms-bpm" type="number" min="40" max="240" value="${esc(String(x.bpm || 120))}"></label>
              <label>Key<input class="ms-key" type="text" value="${esc(x.keyscale || "C major")}"></label>
              <label>Duration (s)<input class="ms-dur" type="number" min="15" max="240" value="${esc(String(Math.round(x.duration || 60)))}"></label>
            </div>
            ${!x.instrumental ? `<label>Lyrics<textarea class="ms-lyrics" rows="4">${esc(showLyrics ? lyr : "")}</textarea></label>` : ""}
            <div class="ms-actions">
              <button class="btn primary ms-regen" data-mregen="1" data-inst="${x.instrumental ? "1" : "0"}">Regenerate with edits</button>
            </div>
          </div>
        </details>`;
        return `<div class="music-card" data-gid="${esc(gid)}">
          <div class="music-head">
            <span class="music-art">${icon("music", "ic")}</span>
            <div class="music-info">
              <div class="music-title">${esc(title)}</div>
              <div class="music-meta">${esc(meta.join(" · ") || "ACE-Step 1.5")}${styleSub && styleSub.toLowerCase() !== title.toLowerCase() ? ` · <span>${esc(styleSub.slice(0, 100))}</span>` : ""}</div>
            </div>
            ${fbBtns}
            <a class="icon-btn music-dl" href="${esc(x.url)}" download="${esc(fname)}" title="Download MP3">${icon("download", "ic sm")}</a>
          </div>
          <audio src="${esc(x.url)}" controls preload="metadata"></audio>
          ${showLyrics ? `<details class="music-lyrics"><summary>Lyrics</summary><pre>${esc(lyr)}</pre></details>` : ""}
          ${specDetail}
        </div>`;
      }
      return `<img src="${esc(x.url)}" alt="${esc(x.prompt || "")}" loading="lazy">`;
    }).join("")}</div>`;
  }

  const WAIT_WORD = { video: "Filming", music: "Composing", edit: "Editing", image: "Painting", ...(AD.waitWords || {}) };
  function waitHTML(kind, prog) {
    const word = WAIT_WORD[kind] || "Painting";
    const has = prog && (prog.pct > 0 || prog.stage);
    const pct = has ? Math.max(0, Math.min(99, Math.round(prog.pct || 0))) : 0;
    const stage = has && prog.stage && !/^(Generating|Starting|Working)$/.test(prog.stage) ? prog.stage : word;
    const label = has ? `${esc(stage)}${pct ? ` · <b>${pct}%</b>` : "…"}` : `${word}…${kind === "video" ? " (1 to 3 min)" : kind === "music" ? " (about 15–30 s)" : ""}`;
    return `<div class="media-wait${kind === "video" ? " video" : kind === "music" ? " audio" : ""}"><span><span class="dots"><i></i><i></i><i></i></span>${label}</span>`
      + (has ? `<i class="media-bar" style="width:${pct}%"></i>` : "") + `</div>`;
  }

  function askQuestionsHTML(res) {
    const aq = res && res.ask_q;
    if (!aq || !Array.isArray(aq.questions) || !aq.questions.length) {
      return `<div class="qcard qcard-wait"><span class="dots"><i></i><i></i><i></i></span>Preparing quick questions…</div>`;
    }
    const tid = res.id;
    // Answered or skipped state -> compact branded summary card
    if (res.status !== "ask_q") {
      if (aq.skipped) {
        return `<div class="qcard qcard-done"><div class="qcard-head"><span class="qcard-badge">Details</span><b>${esc(aq.title || "Quick details")}</b><span class="qcard-meta">Used recommended defaults</span></div></div>`;
      }
      const rows = (aq.answers || []).map((a) => {
        const vals = [...(a.selected || []), ...(a.custom ? [a.custom] : [])];
        return `<div class="qsum-row"><span class="qsum-q">${esc(a.question || "")}</span><span class="qsum-v">${vals.length ? vals.map((v) => `<em>${esc(v)}</em>`).join("") : "<em>Default</em>"}</span></div>`;
      }).join("");
      return `<div class="qcard qcard-done"><div class="qcard-head"><span class="qcard-badge">${icon("check", "ic sm")}</span><b>${esc(aq.title || "Your choices")}</b></div>${rows ? `<div class="qsum-list">${rows}</div>` : ""}</div>`;
    }
    // Interactive waiting state (one question at a time stepper)
    S.qDrafts = S.qDrafts || {};
    const draft = S.qDrafts[tid] || (S.qDrafts[tid] = { _step: 0 });
    const total = aq.questions.length;
    const step = Math.max(0, Math.min(total - 1, draft._step || 0));
    draft._step = step;
    const q = aq.questions[step];
    const d = draft[step] || { selected: [], otherOpen: false, custom: "" };
    const sel = d.selected || [];
    const letters = "ABCDEF";
    const opts = (q.options || []).map((o, oi) => {
      const lbl = typeof o === "string" ? o : (o.label || "");
      const desc = typeof o === "string" ? "" : (o.desc || "");
      const isOn = sel.includes(lbl);
      return `<button type="button" class="qopt${isOn ? " on" : ""}" data-qopt="${step}" data-qid="${esc(tid)}" data-val="${esc(lbl)}" data-multi="${q.multi ? "1" : "0"}">
        <span class="qopt-k">${letters[oi] || (oi + 1)}</span>
        <span class="qopt-txt"><b>${esc(lbl)}</b>${desc ? `<small>${esc(desc)}</small>` : ""}</span>
        <span class="qopt-ck">${icon("check", "ic sm")}</span>
      </button>`;
    }).join("");
    const otherOn = !!d.otherOpen || !!(d.custom && d.custom.trim());
    const dots = aq.questions.map((_, i) => {
      const di = draft[i];
      const done = di && ((di.selected && di.selected.length) || (di.custom && di.custom.trim()));
      return `<button type="button" class="qdot${i === step ? " cur" : ""}${done ? " done" : ""}" data-qstep="${i}" data-qid="${esc(tid)}" title="Question ${i + 1}"></button>`;
    }).join("");
    const isLast = step === total - 1;
    return `<div class="qcard" data-qcard="${esc(tid)}">
      <div class="qcard-head">
        <span class="qcard-badge">Question ${step + 1} of ${total}</span>
        <b>${esc(aq.title || "A few quick details first")}</b>
        <span class="qdots">${dots}</span>
      </div>
      <div class="qitem">
        <div class="qitem-h"><b>${esc(q.question)}</b>${q.multi ? `<span class="qitem-tag">Pick any</span>` : ""}</div>
        <div class="qopts">${opts}
          <button type="button" class="qopt qopt-other${otherOn ? " on" : ""}" data-qother="${step}" data-qid="${esc(tid)}">
            <span class="qopt-k">+</span><span class="qopt-txt"><b>Other…</b><small>Type your own</small></span>
          </button>
        </div>
        ${otherOn ? `<input type="text" class="qother-in" data-qcustom="${step}" data-qid="${esc(tid)}" placeholder="Type your preference…" value="${esc(d.custom || "")}">` : ""}
      </div>
      <div class="qcard-foot">
        ${step > 0 ? `<button type="button" class="btn qback" data-qstep="${step - 1}" data-qid="${esc(tid)}">← Back</button>` : ""}
        <button type="button" class="btn qskip" data-qskip="${esc(tid)}">Skip</button>
        <span style="flex:1"></span>
        ${isLast
          ? `<button type="button" class="btn primary qgo" data-qsubmit="${esc(tid)}">Continue →</button>`
          : `<button type="button" class="btn primary qgo" data-qstep="${step + 1}" data-qid="${esc(tid)}">Next →</button>`}
      </div>
    </div>`;
  }

  function toolHTML(tc, res, msgId) {
    const name = tc.function?.name || "tool";
    if (name === "ask_questions") return askQuestionsHTML(res);
    const args = parseArgs(tc.function?.arguments);
    const [ic, label, sum] = TOOL_META[name] || ["gear", name, () => ""];
    let state = `<span class="tool-state"><i class="spin"></i>${res && res.progress && res.progress.pct ? res.progress.pct + "%" : "Working"}</span>`;
    let body = "";
    if (!res) state = `<span class="tool-state"><i class="spin"></i>Preparing</span>`;
    else if (res.status === "ask") state = `<span class="tool-state">Needs your OK</span>`;
    else if (res.status === "denied") state = `<span class="tool-state bad">Skipped</span>`;
    else if (res.status === "error") state = `<span class="tool-state bad">Failed</span>`;
    else if (res.status === "done") state = `<span class="tool-state ok">${icon("check", "ic sm")}${res.secs != null ? res.secs + "s" : "Done"}</span>`;
    const argText = name === "run_command" ? args.command : name === "write_file" ? `${args.path}\n\n${(args.content || "").slice(0, 4000)}`
      : name === "edit_file" ? (args.edits || []).map((e) => `- ${e.old_text}\n+ ${e.new_text}`).join("\n\n") : JSON.stringify(args, null, 2);
    body = `<div class="lbl">Input</div><pre>${esc(argText || "")}</pre>`;
    if (res && res.content) body += `<div class="lbl">Result</div><pre>${esc(res.content.slice(0, 20000))}</pre>`;
    let ask = "";
    if (res && res.status === "ask") {
      ask = `<div class="ask"><p>Stotle wants to ${esc(label.toLowerCase())}:</p><code>${esc((name === "run_command" ? args.command : sum(args)) || "")}</code>
        ${res.ask_note ? `<div class="ask-note">${esc(res.ask_note)}</div>` : ""}
        <button class="btn primary" data-ask="yes" data-id="${res.id}">Allow</button>
        ${res.no_always ? "" : `<button class="btn" data-ask="always" data-id="${res.id}">Always allow</button>`}
        <button class="btn danger" data-ask="no" data-id="${res.id}">Don't run</button></div>`;
    }
    const isMedia = ["generate_image", "generate_video", "generate_music", "edit_image"].includes(name) || name in (AD.mediaTools || {});
    const waitKind = name === "generate_video" ? "video" : name === "generate_music" ? "music" : name === "edit_image" ? "edit" : (AD.mediaTools || {})[name] || "image";
    const media = res && res.media ? mediaHTML(res.media) : (res && !res.status?.match(/done|error|denied|ask/) && isMedia ? waitHTML(waitKind, res.progress) : "");
    return `<div class="tool" data-tool="${esc(tc.id || "")}">
      <div class="tool-head"><span class="tool-ic">${icon(ic, "ic sm")}</span><span class="tool-name">${esc(label)}</span>
      <span class="tool-sum">${esc(String(sum(args) || ""))}</span>${state}</div>
      <div class="tool-body">${body}</div>${ask}</div>${isMedia ? media : ""}${res && res.shots ? `<div class="rv-shots tool-shots">${res.shots.map((u) => `<img src="${esc(u)}" alt="Screenshot" loading="lazy">`).join("")}</div>` : ""}`;
  }

  function reviewHTML(rv) {
    const live = rv.state !== "done";
    const rnd = rv.of > 1 ? ` (round ${rv.round} of ${rv.of})` : "";
    let head;
    if (rv.state === "looking") head = "Looking at the design" + rnd;
    else if (rv.state === "refining") head = "Improving what it saw" + rnd;
    else if (rv.changes) head = `Refined ${rv.changes === 1 ? "once" : rv.changes + " times"} after looking at it` + (rv.secs ? ` · ${rv.secs}s` : "");
    else if (rv.approved) head = "Checked the design: it looked right";
    else head = rv.error ? "Design check skipped: " + rv.error : "Design check finished";
    const shots = (rv.shots || []).map((u) => `<img src="${esc(u)}" alt="Screenshot" loading="lazy">`).join("");
    const notes = (rv.notes || []).filter(Boolean);
    const body = notes.length ? `<details class="rv-notes"><summary>What it fixed</summary>${notes.map((n, i) =>
      `<div class="rv-note">${notes.length > 1 ? `<b>Round ${i + 1}</b>` : ""}${md.render(n)}</div>`).join("")}</details>` : "";
    return `<div class="review${live ? " live" : ""}"><div class="rv-head">${live ? `<span class="dots"><i></i><i></i><i></i></span>` : "&#10024;"}<span class="${live ? "shimmer" : ""}">${esc(head)}</span></div>` +
      (shots ? `<div class="rv-shots">${shots}</div>` : "") + body + `</div>`;
  }

  function checkHTML(ck) {
    if (ck.state === "checking") return `<div class="review live"><div class="rv-head"><span class="dots"><i></i><i></i><i></i></span><span class="shimmer">Checking the work</span></div></div>`;
    if (ck.state === "pass") return `<div class="check-ok" title="A second pass compared this answer with what the tools actually returned">&#10003; Work checked</div>`;
    const n = (ck.problems || []).length;
    return `<div class="review"><div class="rv-head">&#128269;<span>Checked the work: ${n === 1 ? "one thing" : n + " things"} to fix</span></div>` +
      `<details class="rv-notes" open><summary>What the check found</summary><div class="rv-note"><ol>${(ck.problems || []).map((x) => `<li>${esc(x)}</li>`).join("")}</ol></div></details></div>`;
  }

  function draftToolHTML(td) {
    if (!td || !td.name) return "";
    if (td.name === "ask_questions") {
      return `<div class="qcard qcard-wait"><span class="dots"><i></i><i></i><i></i></span>Preparing quick questions${td.hint ? ` · ${esc(td.hint)}` : "…"}</div>`;
    }
    const [ic, label] = TOOL_META[td.name] || ["gear", td.name];
    const prog = td.lines ? `${td.lines} line${td.lines === 1 ? "" : "s"}` : (td.chars > 80 ? `${Math.round(td.chars / 4)} tok` : "Drafting");
    return `<div class="tool tool-draft${td.tail ? " open" : ""}">
      <div class="tool-head"><span class="tool-ic">${icon(ic, "ic sm")}</span><span class="tool-name">${esc(label)}</span>
      <span class="tool-sum">${esc(td.hint || "")}</span><span class="tool-state"><i class="spin"></i>${esc(prog)}</span></div>
      ${td.tail ? `<div class="tool-body"><pre class="draft-pre">${esc(td.tail)}</pre></div>` : ""}
    </div>`;
  }

  function botHTML(turn, isLast) {
    const msgs = turn.bot;
    let h = "";
    const results = {};
    for (const m of msgs) if (m.role === "tool") results[m.tool_call_id] = m;
    let lastText = "", stats = null, anyStreaming = false;
    for (const m of msgs) {
      if (m.role !== "assistant") continue;
      const revealing = m._shown != null && m.content && m._shown < m.content.length;
      const streaming = m.status === "streaming" || revealing;
      anyStreaming = anyStreaming || streaming;
      if (m.reasoning) {
        const sec = m.thinkSecs ? ` for ${m.thinkSecs}s` : "";
        const live = streaming && !m.content && !(m.tool_calls || []).length;
        h += `<div class="think${m._thinkOpen ? " open" : ""}" data-mid="${m.id}"><button>${icon("chev", "ic sm chev")}<span class="${live ? "shimmer" : ""}">${live ? "Thinking" : "Thought" + sec}</span></button><div class="think-body">${esc(m.reasoning)}</div></div>`;
      }
      if (m.media && m.media.length) h += mediaHTML(m.media);
      if (m.mediaPending) h += waitHTML(m.mediaPending, m.mediaProgress);
      if (m.content) {
        const shown = revealing ? m.content.slice(0, m._shown) : m.content;
        h += `<div class="md${revealing ? " revealing" : ""}" data-mid="${m.id}">${md.render(shown, { streaming })}</div>`; lastText = m.content;
        if (revealing) h += `<button class="reveal-skip" data-act="skip">Show all</button>`;
      }
      for (const tc of m.tool_calls || []) h += toolHTML(tc, results[tc.id], m.id);
      if (streaming && (m.toolDraft || m.toolDrafting) && !(m.tool_calls || []).length) {
        h += draftToolHTML(m.toolDraft || { name: m.toolDrafting });
      } else if (streaming && !m.content && !m.reasoning && !(m.tool_calls || []).length && !m.mediaPending) {
        const w = m.compacting ? "This chat is long: summarising the earlier messages to make room (about a minute)" : m.waking ? "Waking Stotle up… (about 45 s)" : "";
        h += `<div class="waiting"><span class="dots"><i></i><i></i><i></i></span>${w}</div>`;
      }
      if (m.review) h += reviewHTML(m.review);
      if (m.check) h += checkHTML(m.check);
      if (m.status === "error" && m.error) h += `<div class="err">${esc(m.error)}</div>`;
      if (m.stats) stats = m.stats;
    }
    const st = stats && stats.tps ? `<span class="stats">${Math.round(stats.tps)} tok/s${stats.tokens ? " · " + stats.tokens + " tokens" : ""}</span>` : "";
    const acts = anyStreaming || (isLast && S.busy) ? "" : `<div class="bot-acts">
      <button class="icon-btn" data-act="copy" title="Copy">${icon("copy", "ic sm")}</button>
      ${lastText ? `<button class="icon-btn" data-act="speak" title="Read aloud">${icon("speak", "ic sm")}</button>` : ""}
      ${isLast ? `<button class="icon-btn" data-act="redo" title="Try again">${icon("redo", "ic sm")}</button>` : ""}
      <button class="icon-btn" data-act="bdel" title="Delete this reply">${icon("trash", "ic sm")}</button>${st}</div>`;
    return `<div class="bot-row"><img class="bot-ava" src="${avaUrl(96)}" data-ava="96" alt=""><div class="bot-body">${h}${acts}</div></div>`;
  }

  function userHTML(m) {
    const imgs = (AD.userExtras ? AD.userExtras(m) : "") + (m.images || []).map((i) => `<img src="${esc(i.url)}" alt="">`).join("");
    const files = (m.files || []).map((f) => `<span class="file-chip">${icon("file", "ic sm")}${esc(f.name)}</span>`).join("");
    const modeTag = m.mode && m.mode !== "chat" ? `${icon(m.mode === "video" ? "video" : m.mode === "music" ? "music" : (AD.modeIcons || {})[m.mode] || "image", "ic sm")} ` : "";
    return `<div class="user-row" data-mid="${m.id}">${imgs || files ? `<div class="user-files">${imgs}${files}</div>` : ""}
      ${m.content ? `<div class="bubble">${modeTag ? `<span style="opacity:.55;margin-right:4px;vertical-align:-3px;display:inline-block">${modeTag}</span>` : ""}${esc(m.content)}</div>` : ""}
      <div class="user-acts"><button class="icon-btn" data-act="ucopy" title="Copy">${icon("copy", "ic sm")}</button>
      <button class="icon-btn" data-act="uedit" title="Edit">${icon("edit", "ic sm")}</button>
      <button class="icon-btn" data-act="udel" title="Delete this message">${icon("trash", "ic sm")}</button></div></div>`;
  }

  function renderThread(force) {
    setTimeout(() => bpActivity(), 0);   // the browser activity card follows the open chat
    if (!S._meterLive) meterFromChat();
    if (!S.chat || !S.chat.messages.length) {
      inner.innerHTML = heroHTML() + carriedHTML();
      $$(".suggest button", inner).forEach((b) => (b.onclick = () => {
        const s = (SPACES[UI.space] || SPACES.chat).suggest[+b.dataset.i];
        if (s[1] === "Create a picture") setMode("chat");
        $("#input").value = s[3]; autosize(); send();
      }));
      return;
    }
    const turns = turnsOf(S.chat.messages);
    const comp = S.chat.compact;
    let cutTurn = -1;
    if (comp && comp.upto) {
      const i = S.chat.messages.findIndex((m) => m.id === comp.upto);
      const next = S.chat.messages[i + 1];
      if (i >= 0 && next) cutTurn = turns.findIndex((t) => t.user === next || t.bot.includes(next));
    }
    inner.innerHTML = carriedHTML() + turns.map((t, i) => (i === cutTurn ? summaryHTML("The messages above were summarised to keep this chat going. Stotle now works from that summary plus everything below.", comp.summary, "compacted") : "") +
      `<div class="turn" data-t="${i}">${t.user ? userHTML(t.user) : ""}${t.bot.length ? botHTML(t, i === turns.length - 1) : ""}</div>`).join("");
    toBottom(force);
  }
  let rafPending = false, lastPaint = 0, paintCost = 0;

  // Update the page in place: keep every element that did not change (avatar, pictures, preview frames,
  // finished paragraphs) and only touch what grew. Blocks with the same data-key are left alone entirely.
  function morphNode(o, n) {
    if (o.nodeType !== n.nodeType || o.nodeName !== n.nodeName) { o.replaceWith(n); return; }
    if (o.nodeType === 3 || o.nodeType === 8) { if (o.nodeValue !== n.nodeValue) o.nodeValue = n.nodeValue; return; }
    if (o.nodeType !== 1) return;
    const k = o.getAttribute("data-key");
    if (k && k === n.getAttribute("data-key")) return;
    if (o.isEqualNode(n)) return;
    for (const at of [...o.attributes]) if (!n.hasAttribute(at.name)) o.removeAttribute(at.name);
    for (const at of [...n.attributes]) if (o.getAttribute(at.name) !== at.value) o.setAttribute(at.name, at.value);
    if (o.tagName === "IFRAME" || o.tagName === "IMG") return;
    morphChildren(o, n);
  }
  function morphChildren(from, to) {
    const a = [...from.childNodes], b = [...to.childNodes];
    for (let i = 0; i < b.length; i++) {
      if (a[i]) morphNode(a[i], b[i]);
      else from.appendChild(b[i]);
    }
    for (let i = a.length - 1; i >= b.length; i--) a[i].remove();
  }

  function renderLast() {
    if (rafPending) return;
    rafPending = true;
    // a heavy reply (long code) is drawn a little less often, so the screen never stutters
    const gap = Math.min(250, paintCost * 3) - (performance.now() - lastPaint);
    const go = () => requestAnimationFrame(() => {
      rafPending = false;
      if (!S.chat) return;
      const t0 = performance.now();
      const turns = turnsOf(S.chat.messages);
      const i = turns.length - 1;
      const el = inner.querySelector(`.turn[data-t="${i}"]`);
      if (!el) return renderThread();
      const openThinks = new Set($$(".think.open", el).map((x) => x.dataset.mid));
      const openTools = new Set($$(".tool.open", el).map((x) => x.dataset.tool));
      for (const m of turns[i].bot) if (openThinks.has(m.id)) m._thinkOpen = true;
      const tpl = document.createElement("div");
      tpl.innerHTML = `${turns[i].user ? userHTML(turns[i].user) : ""}${turns[i].bot.length ? botHTML(turns[i], true) : ""}`;
      morphChildren(el, tpl);
      openTools.forEach((id) => el.querySelector(`.tool[data-tool="${CSS.escape(id)}"]`)?.classList.add("open"));
      // code that is still being written stays in its box, scrolled to the newest line
      $$(".md-code.open pre", el).forEach((p) => { p.scrollTop = p.scrollHeight; });
      toBottom();
      lastPaint = performance.now();
      paintCost = paintCost * 0.7 + (lastPaint - t0) * 0.3;
    });
    if (gap > 0) setTimeout(go, gap); else go();
  }

  // clicks inside the thread
  // carousels: arrows, dots and swipe position (the slide index is kept on the carousel, so fast clicks never get lost)
  const mcShow = (car, i) => {
    const n = +car.dataset.n;
    car.querySelectorAll(".mc-dots i").forEach((d, k) => d.classList.toggle("on", k === i));
    car.querySelector(".mc-nav.prev").disabled = i <= 0;
    car.querySelector(".mc-nav.next").disabled = i >= n - 1;
  };
  const mcSync = (car) => {
    if (Date.now() < (car._lock || 0)) return;
    const tr = car.querySelector(".mc-track");
    car._i = Math.round(tr.scrollLeft / (tr.clientWidth || 1));
    mcShow(car, car._i);
  };
  inner.addEventListener("scroll", (e) => { const car = e.target.closest?.(".md-carousel"); if (car) mcSync(car); }, true);
  inner.addEventListener("click", (e) => {
    const b = e.target.closest(".mc-nav");
    if (!b) return;
    const car = b.closest(".md-carousel"), tr = car.querySelector(".mc-track"), w = tr.clientWidth || 1;
    const to = Math.max(0, Math.min(+car.dataset.n - 1, (car._i ?? 0) + (b.classList.contains("next") ? 1 : -1)));
    car._i = to; car._lock = Date.now() + 600; mcShow(car, to);
    tr.scrollTo({ left: to * w, behavior: "smooth" });
    setTimeout(() => { if (car._i === to && Math.abs(tr.scrollLeft - to * w) > 2) tr.scrollLeft = to * w; }, 450);  // where smooth scrolling is off
  });
  new MutationObserver(() => $$(".md-carousel:not([data-ok])", inner).forEach((c) => { c.dataset.ok = 1; mcSync(c); }))
    .observe(inner, { childList: true, subtree: true });

  inner.addEventListener("input", (e) => {
    const inp = e.target.closest("[data-qcustom]");
    if (!inp) return;
    const tid = inp.dataset.qid, qi = +inp.dataset.qcustom;
    S.qDrafts = S.qDrafts || {};
    const draft = S.qDrafts[tid] || (S.qDrafts[tid] = { _step: qi });
    const cur = draft[qi] || (draft[qi] = { selected: [], otherOpen: true, custom: "" });
    cur.custom = inp.value;
  });
  inner.addEventListener("keydown", (e) => {
    const inp = e.target.closest("[data-qcustom]");
    if (!inp || e.key !== "Enter") return;
    e.preventDefault();
    const card = inp.closest(".qcard");
    const nextBtn = card && $(".qgo", card);
    if (nextBtn) nextBtn.click();
  });

  inner.addEventListener("click", async (e) => {
    const think = e.target.closest(".think > button");
    if (think) {
      const box = think.parentElement;
      box.classList.toggle("open");
      const m = S.chat?.messages.find((x) => x.id === box.dataset.mid);
      if (m) m._thinkOpen = box.classList.contains("open");
      return;
    }
    const qstep = e.target.closest("[data-qstep]");
    if (qstep) {
      const tid = qstep.dataset.qid, to = +qstep.dataset.qstep;
      S.qDrafts = S.qDrafts || {};
      const draft = S.qDrafts[tid] || (S.qDrafts[tid] = { _step: 0 });
      draft._step = to;
      renderLast();
      return;
    }
    const qopt = e.target.closest("[data-qopt]");
    if (qopt) {
      const tid = qopt.dataset.qid, qi = +qopt.dataset.qopt, val = qopt.dataset.val, multi = qopt.dataset.multi === "1";
      S.qDrafts = S.qDrafts || {};
      const draft = S.qDrafts[tid] || (S.qDrafts[tid] = { _step: qi });
      const cur = draft[qi] || (draft[qi] = { selected: [], otherOpen: false, custom: "" });
      if (multi) {
        const idx = cur.selected.indexOf(val);
        if (idx >= 0) cur.selected.splice(idx, 1); else cur.selected.push(val);
        renderLast();
      } else {
        cur.selected = [val];
        renderLast();
        const tm = S.chat?.messages.find((x) => x.id === tid);
        const total = tm?.ask_q?.questions?.length || 1;
        if (qi < total - 1) {
          setTimeout(() => {
            if (S.qDrafts && S.qDrafts[tid] && S.qDrafts[tid]._step === qi) {
              S.qDrafts[tid]._step = qi + 1;
              renderLast();
            }
          }, 160);
        }
      }
      return;
    }
    const qother = e.target.closest("[data-qother]");
    if (qother) {
      const tid = qother.dataset.qid, qi = +qother.dataset.qother;
      S.qDrafts = S.qDrafts || {};
      const draft = S.qDrafts[tid] || (S.qDrafts[tid] = {});
      const cur = draft[qi] || (draft[qi] = { selected: [], otherOpen: false, custom: "" });
      cur.otherOpen = !cur.otherOpen;
      renderLast();
      if (cur.otherOpen) {
        const inp = $(`.qother-in[data-qid="${tid}"][data-qcustom="${qi}"]`);
        if (inp) inp.focus();
      }
      return;
    }
    const qskip = e.target.closest("[data-qskip]");
    if (qskip && S.runId) {
      const tid = qskip.dataset.qskip;
      const tm = S.chat?.messages.find((x) => x.id === tid);
      if (tm && tm.ask_q) { tm.ask_q.skipped = true; tm.status = "done"; renderLast(); }
      api(`/api/run/${S.runId}/answer`, { method: "POST", body: { tool_id: tid, answer: { skipped: true } } }).catch(() => toast("Could not reach Stotle"));
      return;
    }
    const qsub = e.target.closest("[data-qsubmit]");
    if (qsub && S.runId) {
      const tid = qsub.dataset.qsubmit;
      const tm = S.chat?.messages.find((x) => x.id === tid);
      const qs = tm?.ask_q?.questions || [];
      const draft = (S.qDrafts && S.qDrafts[tid]) || {};
      const answers = qs.map((q, qi) => {
        const d = draft[qi] || {};
        return { id: q.id, question: q.question, selected: d.selected || [], custom: (d.custom || "").trim() };
      });
      if (tm && tm.ask_q) { tm.ask_q.answers = answers; tm.status = "done"; renderLast(); }
      if (S.qDrafts) delete S.qDrafts[tid];
      api(`/api/run/${S.runId}/answer`, { method: "POST", body: { tool_id: tid, answer: { answers } } }).catch(() => toast("Could not reach Stotle"));
      return;
    }
    const askBtn = e.target.closest("[data-ask]");
    if (askBtn && S.runId) {
      const ans = askBtn.dataset.ask, tid = askBtn.dataset.id;
      const tm = S.chat.messages.find((x) => x.id === tid);
      if (tm && tm.status === "ask") { tm.status = ans === "no" ? "denied" : "running"; renderLast(); }
      if (ans === "always" && tm) S.settings.always_allow = [...new Set([...(S.settings.always_allow || []), tm.name])];
      api(`/api/run/${S.runId}/answer`, { method: "POST", body: { tool_id: tid, answer: ans } }).catch(() => toast("Could not reach Stotle"));
      return;
    }
    if (askBtn && S.pendingAsk && S.pendingAsk.id === askBtn.dataset.id) { S.pendingAsk.resolve(askBtn.dataset.ask); return; }
    const th = e.target.closest(".tool-head");
    if (th) { th.parentElement.classList.toggle("open"); return; }
    const img = e.target.closest(".media-grid img, .user-files img, .md-img, .rv-shots img");
    if (img) return lightbox(img.src);
    const mfb = e.target.closest("[data-mfb]");
    if (mfb) {
      const gid = mfb.dataset.gid, rating = mfb.classList.contains("on") ? null : mfb.dataset.mfb;
      api("/api/media/v1/audio/feedback", { method: "POST", body: { gen_id: gid, rating } }).then(() => {
        for (const msg of S.chat?.messages || []) for (const it of msg.media || []) if (it.gen_id === gid) it.feedback = rating;
        const wrap = mfb.closest(".music-fb");
        if (wrap) $$("[data-mfb]", wrap).forEach((b) => b.classList.toggle("on", !!rating && b.dataset.mfb === rating));
        saveChat();
        toast(rating === "up" ? "Saved to Smart Produce memory" : rating === "down" ? "Feedback noted" : "Rating cleared");
      }).catch(() => toast("Could not save feedback"));
      return;
    }
    const mregen = e.target.closest("[data-mregen]");
    if (mregen) {
      if (S.busy) return;
      const card = mregen.closest(".music-card");
      const tags = ($(".ms-tags", card)?.value || "").trim();
      const bpm = parseInt($(".ms-bpm", card)?.value || "120", 10) || 120;
      const keyscale = ($(".ms-key", card)?.value || "C major").trim();
      const dur = parseInt($(".ms-dur", card)?.value || "60", 10) || 60;
      const lyr = ($(".ms-lyrics", card)?.value || "").trim();
      const inst = mregen.dataset.inst === "1";
      if (!tags && !lyr) return;
      await ensureChat();
      const msg = {
        id: uid(), role: "user", content: tags, ts: Date.now() / 1000, mode: "music",
        _musicOverride: { tags, lyrics: lyr, bpm, keyscale, duration: dur, instrumental: inst, skip_smart_produce: true },
      };
      S.chat.messages.push(msg);
      renderThread(true);
      await saveChat();
      await runMedia(msg);
      return;
    }
    const pv = e.target.closest("[data-pv]");
    if (pv) { previewAction(pv); return; }
    const cp = e.target.closest("[data-copy]");
    if (cp) {
      let text = "";
      if (cp.dataset.copy === "code") text = cp.closest(".md-code").querySelector("code").textContent;
      else text = sectionText(cp.closest(".md-h"));
      if (await copyText(text)) flashCopied(cp);
      return;
    }
    const act = e.target.closest("[data-act]")?.dataset.act;
    if (!act) return;
    const turnEl = e.target.closest(".turn");
    const turns = turnsOf(S.chat.messages);
    const t = turns[+turnEl.dataset.t];
    const btn = e.target.closest("[data-act]");
    if (act === "skip") {
      for (const m of t.bot) if (m._reveal) m._reveal.skip();
      return;
    }
    if (act === "copy") {
      const sel = String(getSelection() || "");
      const text = sel && turnEl.contains(getSelection().anchorNode) ? sel : t.bot.filter((m) => m.role === "assistant" && m.content).map((m) => m.content).join("\n\n");
      if (await copyText(text)) flashCopied(btn, true);
    } else if (act === "ucopy") {
      if (await copyText(t.user.content || "")) flashCopied(btn, true);
    } else if (act === "speak") {
      speak(t.bot.filter((m) => m.role === "assistant" && m.content).map((m) => m.content).join("\n\n"), btn);
    } else if (act === "redo") {
      if (S.busy) return;
      const idx = S.chat.messages.indexOf(t.user);
      S.chat.messages = S.chat.messages.slice(0, idx + 1);
      renderThread(true);
      await saveChat();
      if (MEDIA_MODES.includes(t.user.mode)) runMedia(t.user); else runAgent();
    } else if (act === "uedit") {
      if (S.busy) return;
      const idx = S.chat.messages.indexOf(t.user);
      $("#input").value = t.user.content || "";
      S.attachments = [...(t.user.images || []).map((i) => ({ kind: "image", url: i.url })), ...(t.user.files || []).map((f) => ({ kind: "file", ...f }))];
      renderAttachments();
      if (AD.restore) AD.restore(t.user);
      setMode(t.user.mode || "chat");
      S.chat.messages = S.chat.messages.slice(0, idx);
      renderThread(true); autosize(); $("#input").focus();
      saveChat();
    } else if (act === "udel" || act === "bdel") {
      if (S.busy) return toast("Wait for Stotle to finish first");
      const gone = act === "udel" ? [t.user] : t.bot;
      if (!gone.length || !gone[0]) return;
      if (!confirm(act === "udel" ? "Delete this message?" : "Delete this reply?")) return;
      const all = S.chat.messages, comp = S.chat.compact;
      // the summary marker points at a message: if that one goes, move the marker to the one before it
      if (comp && comp.upto && gone.some((m) => m.id === comp.upto)) {
        let k = all.findIndex((m) => m.id === comp.upto) - 1;
        while (k >= 0 && gone.includes(all[k])) k--;
        if (k >= 0) comp.upto = all[k].id; else delete S.chat.compact;
      }
      const keepY = thread.scrollTop;
      S.chat.messages = all.filter((m) => !gone.includes(m));
      renderThread();
      thread.scrollTop = keepY;
      saveChat();
      toast(act === "udel" ? "Message deleted" : "Reply deleted");
    }
  });
  function flashCopied(el, swapIcon) {
    if (swapIcon) {
      const old = el.innerHTML;
      el.innerHTML = icon("check", "ic sm");
      setTimeout(() => (el.innerHTML = old), 1400);
    } else {
      el.classList.add("copied");
      setTimeout(() => el.classList.remove("copied"), 1400);
    }
  }
  function sectionText(h) {
    // heading plus everything after it until a heading of the same or higher level
    const lv = +h.dataset.level;
    const parts = [h.textContent.trim()];
    let n = h.nextElementSibling;
    while (n && !(n.classList.contains("md-h") && +n.dataset.level <= lv)) {
      if (n.classList.contains("md-code")) parts.push("```\n" + n.querySelector("code").textContent + "\n```");
      else if (n.tagName === "UL" || n.tagName === "OL") parts.push([...n.children].map((li, i) => (n.tagName === "OL" ? `${i + 1}. ` : "- ") + li.innerText.trim()).join("\n"));
      else parts.push(n.innerText.trim());
      n = n.nextElementSibling;
    }
    return parts.filter(Boolean).join("\n\n");
  }
  function lightbox(src) {
    const d = document.createElement("div");
    d.className = "lightbox";
    d.innerHTML = `<img src="${esc(src)}" alt=""><a class="btn" href="${esc(src)}" download>Save</a>`;
    d.onclick = (e) => { if (!e.target.closest("a")) d.remove(); };
    document.body.appendChild(d);
  }

  // ------------------------------------------------------------------ composer
  const input = $("#input"), sendBtn = $("#sendBtn");
  function autosize() {
    input.style.height = "auto";
    input.style.height = Math.min(input.scrollHeight, innerHeight * 0.4) + "px";
    updateSend();
  }
  function updateSend() {
    if (S.busy) { sendBtn.disabled = false; sendBtn.classList.add("stop"); sendBtn.innerHTML = icon("stop"); sendBtn.title = "Stop"; return; }
    sendBtn.classList.remove("stop"); sendBtn.innerHTML = icon("send"); sendBtn.title = "Send";
    const own = AD.sendDisabled ? AD.sendDisabled() : null;      // an add-on mode can decide for itself
    sendBtn.disabled = own != null ? own : !input.value.trim() && !S.attachments.length;
  }
  input.addEventListener("input", autosize);
  input.addEventListener("keydown", (e) => {
    if (e.key === "Enter" && !e.shiftKey && !e.isComposing && !narrow()) { e.preventDefault(); if (!S.busy) send(); }
  });
  sendBtn.onclick = () => (S.busy ? stopAll() : send());
  document.addEventListener("keydown", (e) => {
    if ((e.ctrlKey || e.metaKey) && e.shiftKey && e.key.toLowerCase() === "o") { e.preventDefault(); newChat(); }
    if (e.key === "Escape") { $(".lightbox")?.remove(); }
  });

  const MEDIA_MODES = ["image", "video", "music", ...(AD.modes || [])];
  function placeholderFor(m) {
    const own = AD.placeholder ? AD.placeholder(m) : null;
    if (own) return own;
    if (m === "image") return "Describe the picture you want";
    if (m === "video") return "Describe the scene and the motion";
    if (m === "music") return UI.musStyle === "instrumental"
      ? "Describe genre, mood, instruments & tempo (e.g. lo-fi chillhop, Rhodes piano, 85 BPM)"
      : "Describe style & mood — or add [Verse] / [Chorus] lyrics below";
    return (SPACES[UI.space] || SPACES.chat).place;
  }
  function renderExtras() {
    if (AD.render) AD.render();
    input.placeholder = placeholderFor(S.mode);
    updateSend();
  }
  function setMode(m) {
    S.mode = m;
    document.body.classList.toggle("mode-media", m !== "chat");
    $$("#modeSeg button").forEach((b) => b.classList.toggle("on", b.dataset.mode === m));
    input.placeholder = placeholderFor(m);
    $("#thinkChip").classList.toggle("hidden", m !== "chat");
    $("#imgModelChip").classList.toggle("hidden", m !== "image");
    $("#imgSizeChip").classList.toggle("hidden", m !== "image");
    $("#vidChip").classList.toggle("hidden", m !== "video");
    $("#musChip").classList.toggle("hidden", m !== "music");
    renderExtras();
    if (m === "chat" || (AD.modes || []).includes(m)) closeMediaMenu();
  }
  if (AD.init) AD.init({ S, UI, $, $$, esc, icon, input, saveUI, toast, uploadImage, api, toB64, renderLast, renderExtras, setMode });
  $$("#modeSeg button").forEach((b) => (b.onclick = (e) => {
    e.stopPropagation();
    const m = b.dataset.mode;
    if (m === "chat") { setMode(m); input.focus(); return; }
    if (AD.modeClick && AD.modeClick(m)) return;
    const reopen = S.mode !== m || $("#mediaMenu").classList.contains("hidden");
    setMode(m);
    if (reopen) openMediaMenu(m); else closeMediaMenu();
  }));

  const EFFORTS = [["off", "Quick"], ["low", "Think"], ["high", "Think hard"]];
  function renderEffort() {
    const e = S.settings.effort || "low";
    const item = EFFORTS.find((x) => x[0] === e) || EFFORTS[1];
    $("#thinkText").textContent = item[1];
    $("#thinkChip").classList.toggle("on", e !== "off");
    $("#thinkChip").classList.toggle("hard", e === "high");
  }
  $("#thinkChip").onclick = async () => {
    const i = EFFORTS.findIndex((x) => x[0] === (S.settings.effort || "low"));
    S.settings.effort = EFFORTS[(i + 1) % EFFORTS.length][0];
    renderEffort();
    toast(S.settings.effort === "off" ? "Quick answers, no thinking" : S.settings.effort === "low" ? "Thinks briefly first" : "Thinks carefully first");
    api("/api/settings", { method: "PUT", body: { effort: S.settings.effort } }).catch(() => {});
  };
  const IMG_MODELS = [["z-image-turbo", "Fast"], ["krea-2-turbo", "Studio"], ["qwen-image-2.1", "Lifelike"], ...(AD.imgModels || [])];
  const IMG_SIZES = [["1024x1024", "Square"], ["832x1216", "Portrait"], ["1216x832", "Landscape"]];
  const IMG_INFO = { "z-image-turbo": ["Z-Image", "Quick and good all round, about 10 s"],
                     "krea-2-turbo": ["Krea 2", "Best quality and detail, a little slower"],
                     "qwen-image-2.1": ["Qwen Image 2.1", "Most lifelike photos of people and places"], ...(AD.imgInfo || {}) };
  const VID_MODELS = [["ltx-2.5-nvfp4", "LTX 2.5", "LTX"], ...(AD.vidModels || [])];
  const VID_INFO = { "ltx-2.5-nvfp4": ["LTX 2.5", "Cinematic HD with native audio", "Audio"], ...(AD.vidInfo || {}) };
  const VID_SECS = [[3, "3 s", "Short clip"], [5, "5 s", "The usual"], [8, "8 s", "Longer"], [10, "10 s", "Long"], [12, "12 s", "Longest, about 2 minutes"]];
  const VID_SIZES = [["16:9", "Wide"], ["9:16", "Tall"], ["1:1", "Square"]];
  const MUS_SECS = [[30, "30 s", "Quick preview"], [60, "60 s", "Short song"], [120, "2 min", "Full song"], [180, "3 min", "Extended track"]];
  const MUS_STYLES = [["vocals", "Vocals"], ["instrumental", "Instrumental"]];
  const SHAPE_ICON = { Square: "▢", Portrait: "▯", Tall: "▯", Landscape: "▭", Wide: "▭" };

  function openMediaMenu(kind) {
    const menu = $("#mediaMenu");
    const opt = (group, val, on, title, sub, badge) => `<button class="mm-opt${on ? " on" : ""}" data-g="${group}" data-v="${val}">
        <span class="mm-txt"><b>${title}</b>${sub ? `<small>${sub}</small>` : ""}</span>${badge ? `<span class="mm-badge">${badge}</span>` : ""}${icon("check", "ic sm mm-check")}</button>`;
    const shape = (group, val, on, label) => `<button class="mm-shape${on ? " on" : ""}" data-g="${group}" data-v="${val}"><span>${SHAPE_ICON[label] || ""}</span>${label}</button>`;
    let h = "";
    if (kind === "image") {
      h += `<div class="mm-title">Picture model</div>`;
      h += IMG_MODELS.map(([v, tag]) => opt("imgModel", v, UI.imgModel === v, IMG_INFO[v][0], IMG_INFO[v][1], tag)).join("");
      h += `<div class="mm-title">Shape</div><div class="mm-row">${IMG_SIZES.map(([v, l]) => shape("imgSize", v, UI.imgSize === v, l)).join("")}</div>`;
    } else if (kind === "music") {
      const smartOn = UI.musSmart !== false;
      h += `<div class="mm-title">Producer</div>`;
      h += opt("musSmart", smartOn ? "0" : "1", smartOn, "Smart Produce", smartOn ? "Auto-arranges genre, BPM, key & lyrics" : "Off — sends your raw prompt directly", smartOn ? "On" : "Raw");
      h += `<div class="mm-title">Track length</div>`;
      h += `<div class="mm-row">${MUS_SECS.map(([v, l]) => `<button class="mm-shape mm-len${+UI.musSecs === v ? " on" : ""}" data-g="musSecs" data-v="${v}">${l}</button>`).join("")}</div>`;
      h += `<div class="mm-title">Vocals</div><div class="mm-row">${MUS_STYLES.map(([v, l]) => shape("musStyle", v, UI.musStyle === v, l)).join("")}</div>`;
    } else {
      const vidModel = VID_INFO[UI.vidModel] ? UI.vidModel : "ltx-2.5-nvfp4";
      const secsList = (AD.vidSecs || {})[vidModel] || VID_SECS;
      h += `<div class="mm-title">Video model</div>`;
      h += VID_MODELS.map(([v]) => opt("vidModel", v, vidModel === v, VID_INFO[v][0], VID_INFO[v][1], VID_INFO[v][2])).join("");
      h += `<div class="mm-title">Length</div><div class="mm-row">${secsList.map(([v, l]) => `<button class="mm-shape mm-len${+UI.vidSecs === v ? " on" : ""}" data-g="vidSecs" data-v="${v}">${l}</button>`).join("")}</div>`;
      h += `<div class="mm-title">Shape</div><div class="mm-row">${VID_SIZES.map(([v, l]) => shape("vidSize", v, UI.vidSize === v, l)).join("")}</div>`;
    }
    menu.innerHTML = h;
    menu.dataset.kind = kind;
    menu.classList.remove("hidden");
  }
  function closeMediaMenu() { $("#mediaMenu").classList.add("hidden"); }
  $("#mediaMenu").addEventListener("click", (e) => {
    e.stopPropagation();
    const b = e.target.closest("[data-g]");
    if (!b) return;
    const g = b.dataset.g;
    if (g === "musSmart") UI.musSmart = b.dataset.v === "1";
    else UI[g] = (g === "vidSecs" || g === "musSecs") ? +b.dataset.v : b.dataset.v;
    const cap = (AD.vidMaxSecs || {})[UI.vidModel];
    if (g === "vidModel" && cap && +UI.vidSecs > cap) UI.vidSecs = cap;
    if (g === "vidModel" && UI.vidModel === "ltx-2.5-nvfp4" && +UI.vidSecs === 6) UI.vidSecs = 8;
    saveUI(); renderImgChips(); input.placeholder = placeholderFor(S.mode); openMediaMenu($("#mediaMenu").dataset.kind);
  });
  document.addEventListener("click", (e) => { if (!e.target.closest("#mediaMenu")) closeMediaMenu(); });
  document.addEventListener("keydown", (e) => { if (e.key === "Escape") closeMediaMenu(); });

  function renderImgChips() {
    const vm = VID_MODELS.find((x) => x[0] === UI.vidModel) || VID_MODELS[0];
    const vs = (VID_SIZES.find((x) => x[0] === UI.vidSize) || VID_SIZES[0])[1];
    $("#vidText").textContent = innerWidth <= 600 ? `${vm[2]} · ${UI.vidSecs}s` : `${vm[1]} · ${UI.vidSecs} s · ${vs}`;
    const ms = (MUS_STYLES.find((x) => x[0] === UI.musStyle) || MUS_STYLES[0])[1];
    const ml = +UI.musSecs >= 120 ? `${Math.round(+UI.musSecs / 60)}m` : `${UI.musSecs}s`;
    $("#musText").textContent = innerWidth <= 600 ? ml : `${+UI.musSecs >= 120 ? Math.round(+UI.musSecs / 60) + " min" : UI.musSecs + " s"} · ${ms}`;
    $("#imgModelText").textContent = (IMG_MODELS.find((x) => x[0] === UI.imgModel) || IMG_MODELS[0])[1];
    $("#imgSizeText").textContent = (IMG_SIZES.find((x) => x[0] === UI.imgSize) || IMG_SIZES[0])[1];
  }
  addEventListener("resize", renderImgChips);
  const reviewT = $("#reviewToggle");
  api("/api/settings").then((st) => { S.settings = st; reviewT.checked = (st.design_review ?? 2) > 0; }).catch(() => {});
  reviewT.onchange = () => api("/api/settings", { method: "PUT", body: { design_review: reviewT.checked ? 2 : 0 } })
    .then((st) => { S.settings = st; toast(reviewT.checked ? "Design review on" : "Design review off"); }).catch(() => toast("Couldn't save that"));
  const checkT = $("#checkToggle");
  api("/api/settings").then((st) => { checkT.checked = (st.work_check ?? 1) > 0; }).catch(() => {});
  checkT.onchange = () => api("/api/settings", { method: "PUT", body: { work_check: checkT.checked ? 1 : 0 } })
    .then((st) => { S.settings = st; toast(checkT.checked ? "Work check on" : "Work check off"); }).catch(() => toast("Couldn't save that"));
  const smoothT = $("#smoothToggle");
  smoothT.checked = !!UI.smooth;
  smoothT.onchange = () => { UI.smooth = smoothT.checked; saveUI(); };
  $("#imgModelChip").onclick = (e) => { e.stopPropagation(); openMediaMenu("image"); };
  $("#imgSizeChip").onclick = (e) => { e.stopPropagation(); openMediaMenu("image"); };
  $("#vidChip").onclick = (e) => { e.stopPropagation(); openMediaMenu("video"); };
  $("#musChip").onclick = (e) => { e.stopPropagation(); openMediaMenu("music"); };

  // attachments
  $("#attachBtn").onclick = () => $("#fileInput").click();
  $("#fileInput").onchange = (e) => { addFiles([...e.target.files]); e.target.value = ""; };
  input.addEventListener("paste", (e) => {
    const files = [...(e.clipboardData?.files || [])];
    if (files.length) { e.preventDefault(); addFiles(files); }
  });
  const comp = $("#composer");
  ["dragenter", "dragover"].forEach((ev) => document.addEventListener(ev, (e) => { if (e.dataTransfer?.types?.includes("Files")) { e.preventDefault(); comp.classList.add("drag"); } }));
  ["dragleave", "drop"].forEach((ev) => document.addEventListener(ev, () => comp.classList.remove("drag")));
  document.addEventListener("drop", (e) => { if (e.dataTransfer?.files?.length) { e.preventDefault(); addFiles([...e.dataTransfer.files]); } });

  // Phone photos are often 5-12 MB; shrink them before upload so they arrive quickly
  async function shrinkImage(f, max = 2560) {
    if (f.type === "image/gif" || f.size < 1_500_000) return f;
    try {
      const bmp = await createImageBitmap(f);
      const k = Math.min(1, max / Math.max(bmp.width, bmp.height));
      const c = document.createElement("canvas");
      c.width = Math.round(bmp.width * k); c.height = Math.round(bmp.height * k);
      c.getContext("2d").drawImage(bmp, 0, 0, c.width, c.height);
      bmp.close?.();
      const out = await new Promise((res) => c.toBlob(res, "image/jpeg", 0.92));
      return out && out.size < f.size ? new File([out], (f.name || "image").replace(/\.\w+$/, "") + ".jpg", { type: "image/jpeg" }) : f;
    } catch { return f; }
  }
  async function uploadImage(f) {
    const small = await shrinkImage(f);
    const fd = new FormData();
    fd.append("file", small, small.name || "image.jpg");
    const x = await fetch("/api/upload", { method: "POST", body: fd });
    if (!x.ok) throw new Error(await x.text());
    return (await x.json()).url;
  }
  async function addFiles(files) {
    for (const f of files) {
      if (f.type.startsWith("image/")) {
        const tmp = { kind: "image", url: URL.createObjectURL(f), uploading: true };
        S.attachments.push(tmp); renderAttachments();
        tmp.done = uploadImage(f).then((url) => { tmp.url = url; tmp.uploading = false; },
          () => { const i = S.attachments.indexOf(tmp); if (i >= 0) S.attachments.splice(i, 1); toast("That picture could not be added"); });
        await tmp.done;
        renderAttachments();
      } else if (f.size < 2_000_000) {
        const text = await f.text();
        S.attachments.push({ kind: "file", name: f.name, text });
        renderAttachments();
      } else toast(`${f.name} is too big to add as text`);
    }
  }
  function renderAttachments() {
    $("#attachRow").innerHTML = S.attachments.map((a, i) => a.kind === "image"
      ? `<div class="att"><img src="${esc(a.url)}" alt="" style="${a.uploading ? "opacity:.5" : ""}"><button class="x" data-i="${i}">×</button></div>`
      : `<div class="att"><span class="file-chip">${icon("file", "ic sm")}${esc(a.name)}</span><button class="x" data-i="${i}">×</button></div>`).join("");
    $$("#attachRow .x").forEach((b) => (b.onclick = () => { S.attachments.splice(+b.dataset.i, 1); renderAttachments(); }));
    renderExtras();
  }

  // ------------------------------------------------------------------ sending
  async function ensureChat() {
    if (S.chat) return;
    S.chat = { id: uid(), title: "New chat", created: Date.now() / 1000, messages: [] };
    if (S.project) S.chat.project = S.project;
    if (UI.space !== "chat") S.chat.space = UI.space;
    history.replaceState(null, "", `/#${S.chat.id}`);
  }
  async function send() {
    const text = input.value.trim();
    if (S.busy || (!text && !S.attachments.length && !(AD.canSendEmpty && AD.canSendEmpty()))) return;
    const extraUpload = AD.pending ? AD.pending() : null;
    if (S.attachments.some((a) => a.uploading) || extraUpload) {
      // wait for the pictures instead of refusing: big phone photos can take a while over the network
      if (S.waitingUpload) return;
      S.waitingUpload = true; sendBtn.classList.add("working"); toast("Sending once the picture has finished uploading…", 4000);
      await Promise.all([...S.attachments.map((a) => a.done), extraUpload].filter(Boolean)).catch(() => {});
      S.waitingUpload = false; sendBtn.classList.remove("working");
      return send();
    }
    if (AD.beforeSend && AD.beforeSend() === false) return;
    const isNew = !S.chat;
    await ensureChat();
    const msg = { id: uid(), role: "user", content: text, ts: Date.now() / 1000, mode: S.mode };
    const imgs = S.attachments.filter((a) => a.kind === "image").map((a) => ({ url: a.url }));
    const files = S.attachments.filter((a) => a.kind === "file").map((a) => ({ name: a.name, text: a.text }));
    if (imgs.length) msg.images = imgs;
    if (files.length) msg.files = files;
    if (AD.stamp) AD.stamp(msg);
    S.chat.messages.push(msg);
    input.value = ""; S.attachments = []; renderAttachments(); autosize();
    renderThread(true);
    await saveChat();
    if (isNew) { loadList(); if (S.chat.project) loadProjects(); }
    if (MEDIA_MODES.includes(S.mode)) await runMedia(msg);
    else await runAgent();
    if (isNew) refreshTitleSoon(S.chat?.id);
  }

  // ---- HTML / SVG previews
  const PV_FRAME_ATTRS = { sandbox: "allow-scripts allow-modals allow-pointer-lock allow-popups", allow: "fullscreen; autoplay" };
  function makeFrame(code) {
    const f = document.createElement("iframe");
    for (const [k, v] of Object.entries(PV_FRAME_ATTRS)) f.setAttribute(k, v);
    f.setAttribute("referrerpolicy", "no-referrer");
    f.title = "Website preview";
    const put = (c) => { f.srcdoc = /^\s*<!doctype/i.test(c) ? c : "<!doctype html><meta charset=\"utf-8\">" + c; };   // standards mode
    if (needsPack(code)) packDesign(code, "html").then(put, () => put(code));
    else put(code);
    return f;
  }
  function hydratePreviews(root) {
    $$(".pv-frame[data-h]", root || document).forEach((el) => {
      el.removeAttribute("data-h");
      el.appendChild(makeFrame(el.closest(".md-prev").querySelector(".pv-code code").textContent));
    });
  }
  new MutationObserver(() => requestAnimationFrame(() => hydratePreviews())).observe(document.body, { childList: true, subtree: true });
  // downloads carry their pictures inside, so the file works anywhere
  const asDataURL = (b) => new Promise((res) => { const r = new FileReader(); r.onload = () => res(r.result); r.readAsDataURL(b); });
  // Pack a design so it needs nothing from Stotle: pictures, local libraries and fonts go inside it.
  // Previews run in a sandbox with no origin, and Chrome no longer lets such a frame load anything from this
  // laptop (127.0.0.1 or the tailnet), so a preview that points at /libs, /fonts or /gen comes out blank.
  const packCache = new Map();
  const packGet = (u, how) => {
    if (!packCache.has(u)) packCache.set(u, fetch(u).then((r) => { if (!r.ok) throw new Error(r.status); return how === "text" ? r.text() : r.blob().then(asDataURL); }));
    return packCache.get(u).catch((e) => { packCache.delete(u); throw e; });
  };
  const needsPack = (code) => /["'(]\/?(?:libs|fonts|gen)\//.test(code);
  async function packDesign(code, kind) {
    let out = code;
    const urls = [...new Set(out.match(/\/?gen\/[A-Za-z0-9._\/-]+\.(?:png|jpe?g|webp|gif|mp4)/g) || [])].sort((a, b) => b.length - a.length);
    for (const u of urls) {
      try {
        const data = await packGet("/" + u.replace(/^\//, ""), "data");
        out = out.replace(new RegExp(`(["'(=\\s])${u.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")}`, "g"), (m, p) => p + data);
      } catch {}
    }
    if (kind !== "svg") {
      const libs = [...out.matchAll(/<script[^>]*\ssrc=["']\/?libs\/([A-Za-z0-9._-]+\.js)["'][^>]*>\s*<\/script>/g)];
      for (const m of libs) {
        try {
          const js = await packGet("/libs/" + m[1], "text");
          out = out.replace(m[0], () => `<script>/* ${m[1]} */\n${js.replace(/<\/script/gi, "<\\/script")}\n</script>`);
        } catch {}
      }
      const fl = out.match(/<link[^>]*href=["']\/?fonts\/fonts\.css["'][^>]*>/);
      if (fl) {
        try {
          const css = await packGet("/fonts/fonts.css", "text");
          let faces = "";
          for (const blk of css.match(/@font-face\s*{[^}]*}/g) || []) {
            const fam = (blk.match(/font-family:\s*['"]([^'"]+)/) || [])[1];
            const src = (blk.match(/url\(['"]?\.?\/?([^'")]+)['"]?\)/) || [])[1];
            if (!fam || !src || !out.includes(fam)) continue;
            const data = await packGet("/fonts/" + src, "data");
            faces += blk.replace(/url\([^)]*\)/, `url('${data}')`) + "\n";
          }
          out = out.replace(fl[0], () => `<style>\n${faces}</style>`);
        } catch {}
      }
    }
    return out;
  }
  async function downloadDesign(code, kind) {
    toast("Packing everything into one file…");
    const out = await packDesign(code, kind);
    const blob = new Blob([out], { type: kind === "svg" ? "image/svg+xml" : "text/html;charset=utf-8" });
    const a = document.createElement("a");
    a.href = URL.createObjectURL(blob);
    a.download = kind === "svg" ? "stotle-image.svg" : "stotle-site.html";
    document.body.appendChild(a); a.click(); a.remove();
    setTimeout(() => URL.revokeObjectURL(a.href), 4000);
  }

  function previewAction(btn) {
    const card = btn.closest(".md-prev");
    const code = card.querySelector(".pv-code code").textContent;
    const kind = card.dataset.kind;
    const what = btn.dataset.pv;
    if (what === "preview" || what === "code") {
      $$(".pv-tabs button", card).forEach((b) => b.classList.toggle("on", b.dataset.pv === what));
      card.querySelector(".pv-stage").hidden = what === "code";
      card.querySelector(".pv-code").hidden = what !== "code";
    } else if (what === "dl") {
      downloadDesign(code, kind);
    } else if (what === "dl-old") {
      const blob = new Blob([code], { type: kind === "svg" ? "image/svg+xml" : "text/html;charset=utf-8" });
      const a = document.createElement("a");
      a.href = URL.createObjectURL(blob);
      a.download = kind === "svg" ? "stotle-image.svg" : "stotle-site.html";
      document.body.appendChild(a); a.click(); a.remove();
      setTimeout(() => URL.revokeObjectURL(a.href), 4000);
    } else if (what === "full") {
      const ov = document.createElement("div");
      ov.className = "pv-full";
      ov.innerHTML = `<button class="pv-close" title="Close (Esc)">\u2715</button>`;
      if (kind === "svg") { const img = card.querySelector(".pv-svg").cloneNode(); ov.appendChild(img); ov.classList.add("svg"); }
      else ov.appendChild(makeFrame(code));
      const close = () => { ov.remove(); document.removeEventListener("keydown", onKey); };
      const onKey = (e) => { if (e.key === "Escape") close(); };
      ov.querySelector(".pv-close").onclick = close;
      document.addEventListener("keydown", onKey);
      document.body.appendChild(ov);
    }
  }

  // ---- live meter: context used / total, reading speed in, writing speed out
  const CTX_TOTAL = 262144;
  const fmtK = (n) => (n >= 100000 ? Math.round(n / 1000) + "k" : n >= 1000 ? (n / 1000).toFixed(1) + "k" : String(n || 0));
  const fmtT = (n) => (n ? (n >= 1000 ? (n / 1000).toFixed(1) + "k" : Math.round(n)) : "–");
  function showMeter(ctx, total, inTps, outTps, live) {
    total = total || CTX_TOTAL;
    const pct = Math.min(100, (100 * (ctx || 0)) / total);
    $("#ctxFill").style.width = pct + "%";
    $("#meter").classList.toggle("warn", pct > 75);
    $("#meter").classList.toggle("live", !!live);
    $("#ctxTxt").textContent = fmtK(ctx) + " / " + fmtK(total);
    $("#inTxt").textContent = "in " + fmtT(inTps);
    $("#outTxt").textContent = "out " + fmtT(outTps) + (outTps ? " t/s" : "");
  }
  function meterFromChat() {
    let ctx = 0, inT = null, outT = null;
    const ms = (S.chat && S.chat.messages) || [];
    for (let i = ms.length - 1; i >= 0; i--) {
      const st = ms[i].stats;
      if (st && (st.ctx || st.prompt_tokens)) {
        ctx = st.ctx || (st.prompt_tokens || 0) + (st.tokens || 0);
        inT = st.prompt_tps; outT = st.tps; break;
      }
    }
    showMeter(ctx, CTX_TOTAL, inT, outT, false);
  }
  let meterBusy = false;
  setInterval(async () => {
    if (document.hidden || meterBusy) return;
    if (!S.busy) { if (S._meterLive) { S._meterLive = false; meterFromChat(); } return; }
    meterBusy = true;
    try {
      const m = await (await fetch("/api/meter", { cache: "no-store" })).json();
      if (S.busy && (!m.chat || !S.chat || m.chat === S.chat.id)) {
        S._meterLive = true;
        showMeter(m.ctx_used, m.ctx_total, m.in_tps, m.out_tps, m.phase !== "idle");
      }
    } catch {}
    meterBusy = false;
  }, 400);

  function setBusy(b) { S.busy = b; if (!b) { S.stop = false; $("#sendBtn").classList.remove("stopping"); } updateSend(); }
  function stopAll() {
    S.stop = true;
    if (S.jobId) api(`/api/gen/${S.jobId}/cancel`, { method: "POST" }).catch(() => {});
    if (S.mediaJobId) {
      api(`/api/media/v1/media/jobs/${S.mediaJobId}/cancel`, { method: "POST" }).catch(() => {});
      S.mediaJobId = null;
    }
    if (S.runId) {
      api(`/api/run/${S.runId}/cancel`, { method: "POST" }).catch(() => {});
      for (const m of S.chat?.messages || []) if (m._reveal) m._reveal.skip();
      $("#sendBtn").classList.add("stopping");
    }
    if (S.pendingAsk) S.pendingAsk.resolve("no");
  }

  async function streamJob(jobId, m) {
    let from = 0, done = false, tStart = Date.now(), tThinkEnd = null, failures = 0;
    if (UI.smooth) startReveal(m);
    while (!done) {
      try {
        const r = await fetch(`/api/gen/${jobId}/stream?from=${from}`);
        if (r.status === 404) throw Object.assign(new Error("gone"), { gone: true });
        const reader = r.body.getReader();
        const dec = new TextDecoder();
        let buf = "";
        while (true) {
          const { value, done: end } = await reader.read();
          if (end) break;
          buf += dec.decode(value, { stream: true });
          let k;
          while ((k = buf.indexOf("\n\n")) >= 0) {
            const frame = buf.slice(0, k); buf = buf.slice(k + 2);
            const line = frame.split("\n").find((l) => l.startsWith("data: "));
            if (!line) continue;
            from++;
            const ev = JSON.parse(line.slice(6));
            if (ev.t === "status") { m.waking = ev.v === "waking"; renderLast(); refreshStatus(); }
            else if (ev.t === "delta") {
              m.waking = false;
              if (ev.r) m.reasoning = (m.reasoning || "") + ev.r;
              if (ev.c) { if (!tThinkEnd && m.reasoning) tThinkEnd = Date.now(); m.content = (m.content || "") + ev.c; }
              renderLast();
            } else if (ev.t === "tool_progress") { m.toolDrafting = ev.name; m.toolDraft = ev; renderLast(); }
            else if (ev.t === "done") {
              Object.assign(m, { content: ev.content, reasoning: ev.reasoning, status: "done", stats: ev.stats });
              if (ev.tool_calls && ev.tool_calls.length) m.tool_calls = ev.tool_calls;
              if (m.reasoning) m.thinkSecs = Math.max(1, Math.round(((tThinkEnd || Date.now()) - tStart) / 1000));
              done = true;
            } else if (ev.t === "error") { m.status = "error"; m.error = ev.v; done = true; }
          }
        }
        failures = 0;
        if (!done) await sleep(400);
      } catch (err) {
        if (err.gone) { m.status = "error"; m.error = "This reply was interrupted (Stotle restarted)."; done = true; break; }
        failures++;
        await sleep(Math.min(5000, 600 * failures));
      }
    }
    delete m.waking; delete m.toolDrafting; delete m.toolDraft; delete m.job;
    renderLast();
    if (m._reveal) await m._reveal.promise;
  }

  // --- smooth typing: shows the reply at a calm reading pace while the model finishes at full speed ---
  function startReveal(m) {
    m._shown = (m.content || "").length;
    let resolve; const promise = new Promise((r) => (resolve = r));
    let last = performance.now(), carry = 0;
    const finish = () => { delete m._shown; delete m._reveal; renderLast(); resolve(); };
    m._reveal = { promise, skip: () => { m._reveal && (m._reveal.skipped = true); } };
    const tick = () => {
      const now = performance.now(), dt = (now - last) / 1000; last = now;
      const total = (m.content || "").length, backlog = total - m._shown;
      if (m._reveal.skipped || !UI.smooth || m.status === "error") return finish();
      if (backlog <= 0) { if (m.status !== "streaming") return finish(); return void setTimeout(tick, 60); }
      // about 70 characters a second (an easy read), a little quicker when a long reply piles up
      const rate = 70 + Math.min(110, backlog / 12);
      carry += rate * dt;
      let n = Math.floor(carry);
      if (n > 0) {
        carry -= n;
        let to = Math.min(total, m._shown + n);
        const sp = m.content.indexOf(" ", to);            // finish the word, so whole words appear
        if (sp > 0 && sp - to < 14) to = sp + 1;
        m._shown = to;
        renderLast();
      }
      setTimeout(tick, 50);
    };
    setTimeout(tick, 50);
  }

  function askPermission(toolMsg) {
    return new Promise((resolve) => {
      S.pendingAsk = { id: toolMsg.id, resolve: (v) => { S.pendingAsk = null; resolve(v); } };
    });
  }

  async function runAgent() {
    setBusy(true);
    try {
      await saveChat();
      const { run_id } = await api("/api/run", { method: "POST", body: { chat_id: S.chat.id, effort: S.settings.effort } });
      await followRun(run_id);
    } catch (err) {
      toast(String(err.message || err));
      setBusy(false);
    }
  }

  // Watches a run that the laptop carries out. If the phone sleeps or the connection drops it
  // simply reconnects and catches up; leaving the chat only stops watching.
  async function followRun(runId) {
    const chatId = S.chat.id;
    S.runId = runId;
    setBusy(true);
    const token = (S.runToken = {});
    let from = 0, live = false, ended = false, failures = 0;
    const byId = (id) => S.chat && S.chat.messages.find((x) => x.id === id);
    const upsert = (m) => {
      const old = byId(m.id);
      if (old) { for (const k of Object.keys(old)) if (!k.startsWith("_")) delete old[k]; Object.assign(old, m); return old; }
      S.chat.messages.push(m); return m;
    };
    const apply = (ev) => {
      if (ev.t === "live") { if (!live) { live = true; renderThread(); toBottom(true); } return; }
      if (ev.t === "end") { ended = true; return; }
      if (ev.t === "run_error") { toast(ev.v); return; }
      if (ev.t === "compacted") { S.chat.compact = { upto: ev.upto, summary: ev.summary }; toast("Earlier messages summarised to make room"); if (live) renderThread(); return; }
      if (ev.t === "msg") { const m = upsert({ ...ev.m }); if (live && UI.smooth) startReveal(m); if (live) { renderLast(); toBottom(); } return; }
      if (ev.t === "tool") {
        const m = upsert({ ...ev.m });
        if (live) { renderLast(); if (m.status === "ask") toBottom(true); if (m.name === "remember" && m.status === "done") toast("Saved to this chat's notes"); bpAuto(m); }
        if (/^browser/.test(m.name || "")) bpActivity();
        return;
      }
      const m = ev.mid && byId(ev.mid);
      if (!m) return;
      if (ev.t === "status") m.waking = ev.v === "waking";
      else if (ev.t === "delta") { m.waking = false; if (ev.r) m.reasoning = (m.reasoning || "") + ev.r; if (ev.c) m.content = (m.content || "") + ev.c; }
      else if (ev.t === "tool_progress") { m.toolDrafting = ev.name; m.toolDraft = ev; }
      else if (ev.t === "done") {
        Object.assign(m, { content: ev.content, reasoning: ev.reasoning, status: "done", stats: ev.stats });
        if (ev.tool_calls && ev.tool_calls.length) m.tool_calls = ev.tool_calls;
        if (ev.stats && ev.stats.think_secs) m.thinkSecs = ev.stats.think_secs;
        delete m.waking; delete m.toolDrafting; delete m.toolDraft;
      } else if (ev.t === "error") { m.status = "error"; m.error = ev.v; delete m.waking; delete m.toolDrafting; delete m.toolDraft; }
      if (live) renderLast();
    };
    while (!ended && S.runToken === token) {
      const ctl = new AbortController();
      S.runCtl = ctl;
      try {
        const r = await fetch(`/api/run/${runId}/stream?from=${from}`, { signal: ctl.signal });
        if (r.status === 404) break;
        const reader = r.body.getReader(), dec = new TextDecoder();
        let buf = "";
        while (S.runToken === token) {
          const { value, done } = await reader.read();
          if (done) break;
          buf += dec.decode(value, { stream: true });
          let k;
          while ((k = buf.indexOf("\n\n")) >= 0) {
            const frame = buf.slice(0, k); buf = buf.slice(k + 2);
            const line = frame.split("\n").find((l) => l.startsWith("data: "));
            if (!line) continue;
            const ev = JSON.parse(line.slice(6));
            if (ev.t !== "live") from++;
            apply(ev);
          }
        }
        failures = 0;
      } catch (err) {
        if (S.runToken !== token) break;
        failures++;
        await sleep(Math.min(4000, 400 * failures));
      }
    }
    if (S.runToken !== token) return;          // stopped watching (another chat was opened)
    S.runToken = null; S.runCtl = null;
    for (const m of S.chat?.messages || []) if (m._reveal) await m._reveal.promise;
    S.runId = null;
    // the laptop's copy is the true one
    if (S.chat && S.chat.id === chatId) {
      try { const fresh = await api(`/api/chats/${chatId}`); if (S.chat && S.chat.id === chatId) { S.chat = fresh; setTitle(); } } catch {}
    }
    setBusy(false);
    renderThread();
    loadList();
    const last = S.chat?.messages.filter((m) => m.role === "assistant").pop();
    if (live && S.settings.auto_speak && last && last.content && last.status === "done") speak(last.content);
  }

  function detachRun() {
    S.runToken = null;
    if (S.runCtl) S.runCtl.abort();
    S.runCtl = null; S.runId = null;
    setBusy(false);
  }

  async function toB64(url) {
    const blob = await fetch(url).then((r) => { if (!r.ok) throw new Error("A picture could not be read"); return r.blob(); });
    return await new Promise((res) => { const fr = new FileReader(); fr.onload = () => res(String(fr.result).split(",")[1]); fr.readAsDataURL(blob); });
  }
  async function runMedia(userMsg) {
    setBusy(true);
    const kind = userMsg.mode;
    const a = { id: uid(), role: "assistant", content: "", status: "streaming", mediaPending: kind, ts: Date.now() / 1000 };
    if (!S.chat.title || S.chat.title === "New chat") {
      const p = (userMsg.content || (kind === "video" ? "Video" : kind === "music" ? "Music" : ((AD.titles || {})[kind] || [])[0] || "Picture")).replace(/\s+/g, " ").trim();
      S.chat.title = (kind === "video" ? "🎬 " : kind === "music" ? "🎵 " : ((AD.titles || {})[kind] || [])[1] || "🎨 ") + (p.length > 42 ? p.slice(0, 40) + "…" : p);
      setTitle();
    }
    S.chat.messages.push(a);
    renderLast(); toBottom(true);
    const t0 = Date.now();
    try {
      if (AD.runMode && await AD.runMode(kind, userMsg, a, t0)) {
        // a local add-on handled this mode
      } else {
        const body = { _kind: kind, prompt: userMsg.content || "", save_to_gen: true, response_format: "url" };
        const img = (userMsg.images || [])[0];
        if (img) {
          const b64 = await toB64(img.url);
          if (kind === "image") { body._kind = "edit"; body.image = b64; } else body.image = b64;
        }
        if (AD.mediaBody) Object.assign(body, await AD.mediaBody(userMsg));
        if (kind === "image") { body.model = UI.imgModel; body.size = UI.imgSize; }
        else if (kind === "music") {
          const ov = userMsg._musicOverride;
          if (ov) {
            body.prompt = ov.tags;
            body.lyrics = ov.lyrics || "";
            body.bpm = ov.bpm;
            body.keyscale = ov.keyscale;
            body.duration = ov.duration;
            body.instrumental = !!ov.instrumental;
            body.skip_smart_produce = true;
            body.smart_produce = false;
          } else {
            body.duration = +UI.musSecs || 60;
            body.instrumental = UI.musStyle === "instrumental";
            body.smart_produce = UI.musSmart !== false;
          }
        }
        else { body.model = UI.vidModel || "ltx-2.5-nvfp4"; body.seconds = +UI.vidSecs || 5; body.size = UI.vidSize || "16:9"; }
        const { job_id } = await api("/api/media/v1/media/jobs", { method: "POST", body });
        S.mediaJobId = job_id;
        while (true) {
          if (S.stop) {
            api(`/api/media/v1/media/jobs/${job_id}/cancel`, { method: "POST" }).catch(() => {});
            throw new Error("Stopped.");
          }
          await sleep(600);
          let st;
          try { st = await api(`/api/media/v1/media/jobs/${job_id}`); } catch { continue; }
          if (!st.done && st.progress) {
            const was = JSON.stringify(a.mediaProgress || null);
            a.mediaProgress = { pct: st.progress.pct, stage: st.progress.stage };
            if (JSON.stringify(a.mediaProgress) !== was) renderLast();
          }
          if (st.done) {
            if (st.error) throw new Error(st.error);
            const item = (st.result?.data || [])[0] || {};
            if (kind === "music") {
              a.media = [{
                type: "audio",
                url: item.gen_url || item.url,
                title: item.title || "",
                prompt: item.revised_prompt || userMsg.content,
                lyrics: item.lyrics || "",
                duration: st.result?.duration || body.duration,
                bpm: st.result?.bpm || 120,
                keyscale: st.result?.keyscale || "",
                instrumental: !!st.result?.instrumental,
                gen_id: st.result?.gen_id || item.gen_id || "",
                smart_produce: st.result?.smart_produce || item.smart_produce || null,
                audio_qc: st.result?.audio_qc || item.audio_qc || null,
              }];
            } else {
              a.media = [{ type: kind === "video" ? "video" : "image", url: item.gen_url || item.url, prompt: userMsg.content }];
            }
            a.stats = { secs: st.result?.elapsed_sec || Math.round((Date.now() - t0) / 1000) };
            break;
          }
        }
      }
      a.status = "done";
    } catch (err) {
      a.status = "error"; a.error = String(err.message || err);
    } finally {
      S.mediaJobId = null;
      delete a.mediaPending; delete a.mediaProgress;
      setBusy(false);
      renderThread();
      await saveChat();
      loadList();
    }
  }

  function resumeIfStreaming() {
    if (S.chat && S.chat.run_id && !S.runId) { const rid = S.chat.run_id; delete S.chat.run_id; followRun(rid); }
  }

  // ------------------------------------------------------------------ voice
  let rec = null, chunks = [];
  $("#micBtn").onclick = async () => {
    const btn = $("#micBtn");
    if (rec && rec.state === "recording") { rec.stop(); return; }
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      chunks = [];
      rec = new MediaRecorder(stream);
      rec.ondataavailable = (e) => e.data.size && chunks.push(e.data);
      rec.onstop = async () => {
        stream.getTracks().forEach((t) => t.stop());
        btn.classList.remove("rec");
        const blob = new Blob(chunks, { type: rec.mimeType || "audio/webm" });
        btn.disabled = true;
        try {
          const r = await fetch("/api/voice/stt", { method: "POST", body: blob, headers: { "Content-Type": blob.type } }).then((x) => x.json());
          if (r.text) { input.value = (input.value ? input.value + " " : "") + r.text.trim(); autosize(); input.focus(); }
          else toast("I didn't catch that");
        } catch { toast("Voice is not available right now"); }
        btn.disabled = false;
      };
      rec.start();
      btn.classList.add("rec");
    } catch { toast("Microphone not available (on the phone, use the https address)"); }
  };
  let audio = null;
  async function speak(text, btn) {
    if (audio) { audio.pause(); audio = null; if (btn) return; }
    try {
      const r = await fetch("/api/voice/tts", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ text: text.slice(0, 4000), voice: S.settings.voice || "ava" }) });
      if (r.status === 503) return toast("No voice is installed on this PC yet. The README shows how to add one.", 5000);
      if (!r.ok || r.status === 204) return toast("Nothing to read");
      audio = new Audio(URL.createObjectURL(await r.blob()));
      audio.onended = () => (audio = null);
      audio.play();
    } catch { toast("Voice is not available right now"); }
  }

  // ------------------------------------------------------------------ status
  const ENGINE_TEXT = { ready: "Ready", starting: "Waking up…", stopping: "Going to sleep…", stopped: "Asleep", error: "Problem" };
  async function refreshStatus() {
    try {
      // a visible, focused page says so: Stotle then skips pop-ups, since you are looking at it
      const s = await api("/api/status" + (document.visibilityState === "visible" && document.hasFocus() ? "?v=1" : ""));
      S.engine = s.engine;
      const st = s.engine.state;
      let text = ENGINE_TEXT[st] || st;
      if (st === "stopped" && s.engine.detail) text = s.engine.detail.includes("Another app") ? "Paused for another app" : "Asleep";
      for (const id of ["#engineDot", "#chipDot"]) $(id).className = "dot " + st;
      $("#engineText").textContent = text + (st === "ready" ? " · " + (S.engine.short || "local model") : "");
      $("#chipText").textContent = st === "ready" ? "Stotle" : text;
      $("#statusChip").title = s.engine.detail || "";
    } catch {
      for (const id of ["#engineDot", "#chipDot"]) $(id).className = "dot error";
      $("#engineText").textContent = "Offline"; $("#chipText").textContent = "Offline";
    }
  }
  $("#enginePill").onclick = () => openSettings();

  // ------------------------------------------------------------------ settings
  async function openSettings() {
    if (narrow()) setSide(false);
    const [settings, mem, voice, tools, auto] = await Promise.all([
      api("/api/settings"), api("/api/memory"), api("/api/voice/health").catch(() => null), api("/api/tools"),
      api("/api/automations").catch(() => ({ schedule: [], watch: [] })),
    ]);
    S.settings = settings;
    const wrap = document.createElement("div");
    wrap.className = "sheet-wrap";
    const st = S.engine.state;
    wrap.innerHTML = `<div class="sheet">
      <header><h2>Settings</h2><button class="icon-btn" data-close>${icon("x")}</button></header>
      <h3>Look</h3>
      <div class="field"><label>Appearance</label><div class="seg" id="themeSeg">${["system", "light", "dark"].map((t) => `<button data-v="${t}" class="${UI.theme === t ? "on" : ""}">${t[0].toUpperCase() + t.slice(1)}</button>`).join("")}</div></div>
      <h3>Model</h3>
      <div class="field"><div><label>${esc(S.engine.label || "Local model")}</label><small>${esc((ENGINE_TEXT[st] || st) + (S.engine.detail ? " · " + S.engine.detail : ""))}</small></div>
        <div style="display:flex;gap:8px"><button class="btn" data-eng="wake">Wake</button><button class="btn" data-eng="sleep">Sleep</button></div></div>
      <div class="field"><div><label>Thinking</label><small>How much it thinks before answering</small></div><div class="seg" id="effSeg">${EFFORTS.map((e) => `<button data-v="${e[0]}" class="${(settings.effort || "low") === e[0] ? "on" : ""}">${e[1]}</button>`).join("")}</div></div>
      <h3>Voice</h3>
      <div class="field"><label>Voice</label><select id="voiceSel">${(voice?.voices || [{ key: "ava", label: "Ava" }]).map((v) => `<option value="${v.key}" ${settings.voice === v.key ? "selected" : ""}>${esc(v.label)}</option>`).join("")}</select></div>
      <div class="field"><div><label>Read replies aloud</label><small>Speaks each answer when it finishes</small></div><button class="toggle ${settings.auto_speak ? "on" : ""}" id="autoSpeak"></button></div>
      <h3>Tools</h3>
      <div class="field"><div><label>Let Stotle use tools</label><small>Files, commands, web pages, pictures, memory</small></div><button class="toggle ${settings.tools_enabled !== false ? "on" : ""}" id="toolsOn"></button></div>
      <div class="field"><div><label>Working folder</label><small>Where file and command tools start</small></div><input type="text" id="cwd" value="${esc(settings.cwd || "")}"></div>
      <div class="field"><div><label>Runs without asking</label><small>Commands and file changes normally ask first</small></div>
        <div class="tags" id="allowTags">${(settings.always_allow || []).map((n) => `<span class="tag">${esc((TOOL_META[n] || [0, n])[1])}<button data-rm="${n}">×</button></span>`).join("") || '<small style="color:var(--ink-3)">Nothing yet</small>'}</div></div>
      <div class="field"><div><label>Show Stotle's browser</label><small>Off: it browses out of sight. On: a Chrome window on this PC you can log in to or take over</small></div><button class="toggle ${settings.browser_visible ? "on" : ""}" id="browserVis"></button></div>
      <h3>Notifications</h3>
      <div class="field"><div><label>Pop up when a task finishes</label><small id="pushHint">On this device: a notification when Stotle finishes or needs your OK while you are not looking at it. Turn it on separately on each PC or phone.</small></div>
        <span style="display:flex;gap:8px;align-items:center"><button class="btn" id="pushTest" hidden>Test</button><button class="toggle" id="pushOn"></button></span></div>
      <h3>Chats</h3>
      <div class="field"><div><label>Delete all chats</label><small>Every chat in every tab and project. Projects, memory and settings stay. To delete only some, hold a chat in the sidebar and pick the others.</small></div><button class="btn danger" id="wipeChats">Delete all</button></div>
      <h3>Automations</h3>
      <div id="autoList">${autoRows(auto)}</div>
      <small class="auto-hint">To add one, ask Stotle, for example: “every Monday at 9:00 summarise the news about X” or “watch my Downloads folder”.</small>
      <h3>Memory</h3>
      <textarea id="memory" placeholder="Things about you that every chat should know. Only you edit this: Stotle saves its own notes inside each chat, never here.">${esc(mem.text || "")}</textarea>
      <h3>Your instructions</h3>
      <textarea id="instr" placeholder="How should Stotle answer? For example: be brief, use British English, explain like I'm new to this.">${esc(settings.instructions || "")}</textarea>
      <div class="row-btns"><button class="btn" data-close>Cancel</button><button class="btn primary" id="saveSettings">Save</button></div>
    </div>`;
    document.body.appendChild(wrap);
    const close = () => wrap.remove();
    wrap.addEventListener("click", (e) => { if (e.target === wrap || e.target.closest("[data-close]")) close(); });
    $$("#themeSeg button", wrap).forEach((b) => (b.onclick = () => { UI.theme = b.dataset.v; saveUI(); applyTheme(); $$("#themeSeg button", wrap).forEach((x) => x.classList.toggle("on", x === b)); }));
    let eff = settings.effort || "low";
    $$("#effSeg button", wrap).forEach((b) => (b.onclick = () => { eff = b.dataset.v; $$("#effSeg button", wrap).forEach((x) => x.classList.toggle("on", x === b)); }));
    $$(".toggle", wrap).forEach((t) => (t.onclick = () => t.classList.toggle("on")));
    {
      const tg = $("#pushOn", wrap), test = $("#pushTest", wrap), hint = $("#pushHint", wrap);
      const show = (st) => {
        tg.classList.toggle("on", st === "on"); test.hidden = st !== "on";
        if (st === "unsupported") { tg.disabled = true; hint.textContent = location.protocol === "https:" || ["localhost", "127.0.0.1"].includes(location.hostname)
          ? "This browser does not support notifications. On an iPhone, add Stotle to the Home Screen first and open it from there."
          : "Notifications need a secure (https) address. Open Stotle on this device through an https link."; }
        if (st === "denied") hint.textContent = "Notifications are blocked for Stotle in this browser. Allow them in the browser's site settings, then turn this on.";
      };
      pushState().then(show);
      tg.onclick = async () => {
        tg.disabled = true;
        try { show(tg.classList.contains("on") ? await pushDisable() : await pushEnable()); }
        catch (e) { toast("Notifications could not be changed: " + (e.message || e)); show(await pushState()); }
        tg.disabled = false;
      };
      test.onclick = async () => {
        const r = await api("/api/push/test", { method: "POST", body: {} }).catch(() => ({}));
        toast(r.ok ? "Sent: it should pop up in a moment" : "It could not be sent (the PC needs an internet connection for notifications)");
      };
    }
    let allow = [...(settings.always_allow || [])];
    $$("[data-rm]", wrap).forEach((b) => (b.onclick = () => { allow = allow.filter((x) => x !== b.dataset.rm); b.parentElement.remove(); }));
    $$("[data-eng]", wrap).forEach((b) => (b.onclick = async () => {
      await api(`/api/engine/${b.dataset.eng}`, { method: "POST" });
      toast(b.dataset.eng === "wake" ? "Waking the model (about 45 s)" : "Putting the model to sleep");
      setTimeout(refreshStatus, 800);
    }));
    const wireAuto = () => $$("#autoList [data-auto]", wrap).forEach((b) => (b.onclick = async () => {
      const [kind, id, act] = b.dataset.auto.split(":");
      if (act === "open") { close(); return openChat(id); }
      if (act === "delete" && !confirm("Delete this automation? Its chat stays.")) return;
      const r = await api(`/api/automations/${kind}/${id}/${act}`, { method: "POST" }).catch((e) => ({ message: String(e) }));
      if (act === "run") { toast("Running it now"); close(); if (r.chat_id) { await loadList(); openChat(r.chat_id); } return; }
      $("#autoList", wrap).innerHTML = autoRows(await api("/api/automations")); wireAuto();
    }));
    wireAuto();
    $("#wipeChats", wrap).onclick = async () => {
      const n = S.chats.length;
      if (!n) return toast("There are no chats to delete");
      if (!confirm(`Delete all ${n} chats, in every tab and project? This cannot be undone.`)) return;
      close();
      await deleteChats({ all: true }, n);
    };
    $("#saveSettings", wrap).onclick = async () => {
      S.settings = await api("/api/settings", { method: "PUT", body: {
        effort: eff, voice: $("#voiceSel", wrap).value, auto_speak: $("#autoSpeak", wrap).classList.contains("on"),
        tools_enabled: $("#toolsOn", wrap).classList.contains("on"), cwd: $("#cwd", wrap).value.trim(),
        always_allow: allow, instructions: $("#instr", wrap).value,
        browser_visible: $("#browserVis", wrap).classList.contains("on"),
      } });
      await api("/api/memory", { method: "PUT", body: { text: $("#memory", wrap).value } });
      renderEffort(); close(); toast("Saved");
    };
  }
  $("#openSettings").onclick = openSettings;

  function autoRows(auto) {
    const row = (kind, x) => {
      const what = kind === "schedule"
        ? `${x.when}${x.next_run && x.enabled ? " · next " + new Date(x.next_run * 1000).toLocaleString([], { weekday: "short", hour: "2-digit", minute: "2-digit" }) : ""}`
        : `${x.path} ${x.pattern && x.pattern !== "*" ? x.pattern : ""}${x.contains ? " · lines with " + x.contains : ""}`;
      const k = `${kind}:${x.id}`;
      return `<div class="auto-row${x.enabled ? "" : " off"}">
        <div class="auto-main"><b>${kind === "schedule" ? "⏰" : "📁"} ${esc(x.name)}</b><small>${esc(what)}${x.enabled ? "" : " · paused"}</small>
        ${x.prompt ? `<small class="auto-prompt">${esc(x.prompt)}</small>` : ""}</div>
        <div class="auto-btns">${x.chat_id ? `<button class="btn" data-auto="${kind}:${x.chat_id}:open">Chat</button>` : ""}
        ${kind === "schedule" ? `<button class="btn" data-auto="${k}:run">Run now</button>` : ""}
        <button class="btn" data-auto="${k}:${x.enabled ? "pause" : "resume"}">${x.enabled ? "Pause" : "Resume"}</button>
        <button class="btn danger" data-auto="${k}:delete">Delete</button></div></div>`;
    };
    const rows = [...auto.schedule.map((x) => row("schedule", x)), ...auto.watch.map((x) => row("watch", x))];
    return rows.join("") || '<small style="color:var(--ink-3)">None yet</small>';
  }

  // ------------------------------------------------------------------ notifications (Web Push, per device)
  const pushOK = () => "serviceWorker" in navigator && "PushManager" in window && "Notification" in window;
  const b64u8 = (s) => Uint8Array.from(atob(s.replace(/-/g, "+").replace(/_/g, "/") + "=".repeat((4 - s.length % 4) % 4)), (c) => c.charCodeAt(0));
  async function pushSub() { const reg = await navigator.serviceWorker.getRegistration("/"); return reg ? reg.pushManager.getSubscription() : null; }
  async function pushState() {
    if (!pushOK()) return "unsupported";
    if (Notification.permission === "denied") return "denied";
    try { return (await pushSub()) ? "on" : "off"; } catch { return "off"; }
  }
  async function pushEnable() {
    if ((await Notification.requestPermission()) !== "granted") return "denied";
    await navigator.serviceWorker.register("/sw.js", { scope: "/" });
    const reg = await navigator.serviceWorker.ready;
    const key = (await api("/api/push/key")).key;
    const sub = (await reg.pushManager.getSubscription()) || (await reg.pushManager.subscribe({ userVisibleOnly: true, applicationServerKey: b64u8(key) }));
    await api("/api/push/subscribe", { method: "POST", body: sub.toJSON() });
    localStorage.setItem("stotle.push", "1");
    toast("Notifications are on for this device");
    return "on";
  }
  async function pushDisable() {
    localStorage.removeItem("stotle.push");
    const sub = await pushSub();
    if (sub) { await api("/api/push/unsubscribe", { method: "POST", body: { endpoint: sub.endpoint } }).catch(() => {}); await sub.unsubscribe(); }
    return "off";
  }
  if (pushOK()) {
    navigator.serviceWorker.addEventListener("message", (e) => { if (e.data && e.data.t === "open-chat" && e.data.cid && !(S.chat && S.chat.id === e.data.cid)) openChat(e.data.cid); });
    // keep the server's list fresh (the browser may renew a subscription on its own)
    // and if the browser dropped it while the switch is still on, subscribe again without asking
    if (Notification.permission === "granted") (async () => {
      let sub = await pushSub();
      if (!sub && localStorage.getItem("stotle.push") === "1") {
        await navigator.serviceWorker.register("/sw.js", { scope: "/" });
        const reg = await navigator.serviceWorker.ready;
        sub = await reg.pushManager.subscribe({ userVisibleOnly: true, applicationServerKey: b64u8((await api("/api/push/key")).key) });
      }
      if (sub) { localStorage.setItem("stotle.push", "1"); await api("/api/push/subscribe", { method: "POST", body: sub.toJSON() }); }
    })().catch(() => {});
  }

  // ------------------------------------------------------------------ Stotle's browser, live in a side panel
  const BP = { open: false, seq: 0, gen: 0, q: Promise.resolve(), dismissed: new Set() };
  const bpImg = $("#bpImg"), bpUrl = $("#bpUrl");
  function bpSet(open) {
    BP.open = open;
    document.body.classList.toggle("bp-on", open);
    $("#browserTop").classList.toggle("on", open);
    if (open) { bpLoop(); bpActivity(); } else BP.gen++;
  }
  async function bpLoop() {
    const gen = ++BP.gen; BP.seq = 0;
    while (BP.open && gen === BP.gen) {
      try {
        const r = await fetch(`/api/browser/view?after=${BP.seq}`).then((x) => x.json());
        if (gen !== BP.gen) return;
        if (!r.running) {
          bpImg.classList.remove("on"); $("#bpEmpty").classList.remove("hidden"); $("#bpBusy").classList.add("hidden"); $("#bpAct").classList.add("hidden");
          BP.seq = 0; await sleep(2500); continue;
        }
        if (r.img) { bpImg.src = r.img; bpImg.classList.add("on"); $("#bpEmpty").classList.add("hidden"); $("#bpAct").classList.remove("hidden"); }
        BP.seq = r.seq;
        if (document.activeElement !== bpUrl) bpUrl.value = r.url && r.url !== "about:blank" ? r.url : "";
        $("#bpBusy").classList.toggle("hidden", !r.busy);
        await sleep(120);                      // at most ~8 pictures a second: light over the tailnet
      } catch { await sleep(2000); }
    }
  }
  // the user's own input goes to the browser in order
  const bpSend = (body) => (BP.q = BP.q.then(() => fetch("/api/browser/input", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) })
    .then((r) => r.json()).then((r) => { if (r && r.ok === false && r.error) toast(r.error); }).catch(() => {})));
  const bpRel = (e) => { const b = bpImg.getBoundingClientRect(); return { x: (e.clientX - b.left) / b.width, y: (e.clientY - b.top) / b.height }; };
  let bpTyped = "", bpTimer = 0;
  const bpFlush = () => { if (bpTyped) { const t = bpTyped; bpTyped = ""; bpSend({ kind: "type", text: t }); } };
  bpImg.addEventListener("click", (e) => { bpImg.focus(); bpFlush(); bpSend({ kind: "click", ...bpRel(e) }); });
  const BP_KEYS = new Set(["Enter", "Tab", "Escape", "Backspace", "Delete", "ArrowDown", "ArrowUp", "ArrowLeft", "ArrowRight", "PageDown", "PageUp", "Home", "End"]);
  bpImg.addEventListener("keydown", (e) => {
    if (e.ctrlKey || e.metaKey || e.altKey) return;
    if (e.key.length === 1) { e.preventDefault(); bpTyped += e.key; clearTimeout(bpTimer); bpTimer = setTimeout(bpFlush, 60); return; }
    if (BP_KEYS.has(e.key)) { e.preventDefault(); bpFlush(); bpSend({ kind: "key", key: e.key }); }
  });
  bpImg.addEventListener("paste", (e) => { const t = e.clipboardData?.getData("text"); if (t) { e.preventDefault(); bpFlush(); bpSend({ kind: "type", text: t }); } });
  let bpDy = 0, bpWheelT = 0, bpLast = null;
  const bpScroll = (dy, pos) => { bpDy += dy; bpLast = pos; if (!bpWheelT) bpWheelT = setTimeout(() => { bpSend({ kind: "scroll", dy: bpDy, ...bpLast }); bpDy = 0; bpWheelT = 0; }, 80); };
  bpImg.addEventListener("wheel", (e) => { e.preventDefault(); bpScroll(e.deltaY, bpRel(e)); }, { passive: false });
  let bpTouchY = null;
  bpImg.addEventListener("touchstart", (e) => { bpTouchY = e.touches[0].clientY; }, { passive: true });
  bpImg.addEventListener("touchmove", (e) => { if (bpTouchY == null) return; e.preventDefault(); const y = e.touches[0].clientY;
    bpScroll((bpTouchY - y) * 2, bpRel(e.touches[0])); bpTouchY = y; }, { passive: false });
  $("#bpForm").onsubmit = (e) => { e.preventDefault(); const u = bpUrl.value.trim(); if (!u) return; bpUrl.blur(); bpSend({ kind: "navigate", url: u }).then(() => { if (BP.open) bpLoop(); }); bpImg.focus(); };
  $$("[data-bp]").forEach((b) => (b.onclick = () => {
    const a = b.dataset.bp;
    if (a === "close") { bpSet(false); if (S.chat) BP.dismissed.add(S.chat.id); return; }
    bpSend({ kind: a });
  }));
  $("#browserTop").onclick = () => bpSet(!BP.open);
  // the activity card under the picture: Stotle's browser steps in this chat, newest first
  const bpHost = (u) => { try { return new URL(/^[a-z]+:\/\//i.test(u) ? u : "https://" + u).hostname.replace(/^www\./, ""); } catch { return u || "a page"; } };
  function bpStep(m) {
    const a = parseArgs(m.args || "{}"), act = a.action || "";
    if (m.name === "browser_act") {
      if (a.description) return a.description.replace(/^./, (c) => c.toUpperCase());
      return { click: "Clicked on the page", click_at: "Clicked on the page", type: "Typed into the page", type_at: "Typed into the page",
        select: "Chose an option", drag: "Dragged on the page", press: `Pressed ${a.key || "a key"}` }[act] || "Used the page";
    }
    return { open: `Opened ${bpHost(a.url)}`, read: "Read the page", scroll: `Scrolled ${a.direction === "up" ? "up" : "down"}`, back: "Went back",
      screenshot: "Looked at the page", hover: "Pointed at a menu", wait: "Waited for the page", tabs: "Checked the open tabs", switch_tab: "Switched tab", show: "Showed the browser window", hide: "Hid the browser window", close: "Closed the browser" }[act] || "Used the browser";
  }
  function bpActivity() {
    if (!BP.open) return;
    const msgs = S.chat?.messages || [], callArgs = {};
    for (const x of msgs) for (const tc of x.tool_calls || []) callArgs[tc.id] = tc.function?.arguments;
    const steps = msgs.filter((m) => m.role === "tool" && /^browser/.test(m.name || ""))
      .map((m) => (m.args || !callArgs[m.tool_call_id] ? m : { ...m, args: callArgs[m.tool_call_id] }));
    const icon = (st) => st === "done" ? '<i class="st ok">✓</i>' : st === "error" ? '<i class="st bad">!</i>'
      : st === "ask" ? '<i class="st wait">?</i>' : '<i class="st run"></i>';
    $("#bpActN").textContent = steps.length ? `${steps.length} step${steps.length === 1 ? "" : "s"} in this chat` : "";
    $("#bpActList").innerHTML = steps.length
      ? steps.slice(-8).reverse().map((m) => `<li class="${m.status === "running" || m.status === "streaming" ? "now" : ""}">${icon(m.status)}<span>${esc(bpStep(m))}</span>${m.status === "ask" ? "<small>waiting for you</small>" : ""}</li>`).join("")
      : '<li class="none"><span>Nothing yet in this chat. Ask Stotle to look something up, or type an address above.</span></li>';
  }
  // drag the panel's left edge to set its width (remembered); double-click to go back to the default
  (() => {
    const pane = $("#bpane"), grip = $("#bpGrip");
    const setW = (w) => { if (w) { pane.style.flexBasis = w + "px"; pane.style.maxWidth = "none"; } else { pane.style.flexBasis = ""; pane.style.maxWidth = ""; } };
    setW(+localStorage.getItem("stotle.bpW") || 0);
    grip.addEventListener("pointerdown", (e) => {
      if (narrow()) return;
      e.preventDefault(); grip.setPointerCapture(e.pointerId); document.body.classList.add("bp-drag");
      const move = (ev) => setW(Math.round(Math.max(380, Math.min(innerWidth - ev.clientX, innerWidth - 400 - ($(".side")?.getBoundingClientRect().right || 0)))));
      const up = () => { grip.removeEventListener("pointermove", move); document.body.classList.remove("bp-drag");
        localStorage.setItem("stotle.bpW", parseInt(pane.style.flexBasis) || ""); };
      grip.addEventListener("pointermove", move); grip.addEventListener("pointerup", up, { once: true });
    });
    grip.addEventListener("dblclick", () => { setW(0); localStorage.removeItem("stotle.bpW"); });
  })();
  // when Stotle starts browsing in this chat, open the panel (desktop), unless it was closed in this chat
  function bpAuto(m) {
    if (!m || !/^browser/.test(m.name || "") || BP.open || narrow()) return;
    if (S.chat && BP.dismissed.has(S.chat.id)) return;
    if (m.name === "browser" && /show|hide|close/.test(parseArgs(m.args || "{}").action || "")) return;
    bpSet(true);
  }

  // ------------------------------------------------------------------ boot
  async function boot() {
    applyTheme();
    if (!narrow() && UI.side) document.body.classList.remove("side-closed");
    setMode("chat"); renderImgChips();
    try { S.settings = await api("/api/settings"); } catch {}
    try { (await api("/api/tools")).forEach((t) => (S.tools[t.name] = t)); } catch {}
    renderEffort();
    await loadProjects();
    await loadList();
    const id = location.hash.slice(1);
    $("#spaceTabs").addEventListener("click", (e) => { const b = e.target.closest("button[data-space]"); if (b) setSpace(b.dataset.space); });
    if (id && S.chats.some((c) => c.id === id)) await openChat(id); else { setSpace(UI.space, true); renderList(); renderThread(); }
    refreshStatus();
    setInterval(refreshStatus, 5000);
    if (!narrow()) input.focus();
    autosize();
  }

  // ------------------------------------------------------------------ voice call
  // The page listens all the time and decides when you have finished a sentence; the laptop hears it,
  // answers and speaks back a sentence at a time. Talk over Stotle to interrupt it.
  const CALL = { on: false };
  const MIC_TRIES = [
    { echoCancellation: true, noiseSuppression: true, autoGainControl: true },
    true,
    { echoCancellation: false, noiseSuppression: false, autoGainControl: false },
  ];

  // Some phones (often with Bluetooth headphones while another app plays sound) hand the page a silent
  // microphone. When that happens, open it again a different way.
  async function retryMic() {
    if (!CALL.on || CALL.micTry >= MIC_TRIES.length - 1 || CALL.retrying) return;
    CALL.retrying = true;
    CALL.micTry++;
    try {
      CALL.stream.getTracks().forEach((t) => t.stop());
      const st = await navigator.mediaDevices.getUserMedia({ audio: MIC_TRIES[CALL.micTry] });
      try { CALL.src.disconnect(); } catch {}
      CALL.stream = st;
      CALL.src = CALL.ctx.createMediaStreamSource(st);
      CALL.src.connect(CALL.node);
      CALL.track = st.getAudioTracks()[0];
      CALL.diag.errors.push("silent mic, reopened with setting " + CALL.micTry);
      CALL.zeroRun = 0; CALL.micAlive = false;
      setCallState("listen");
    } catch (err) {
      CALL.diag.errors.push("reopen " + CALL.micTry + ": " + (err.message || err));
    }
    CALL.retrying = false;
  }
  const WORKLET = `class Cap extends AudioWorkletProcessor { process(i) { const c = i[0] && i[0][0]; if (c) this.port.postMessage(c.slice(0)); return true; } }
    registerProcessor("stotle-cap", Cap);`;

  async function startCall() {
    if (CALL.on) return;
    if (S.busy) { toast("Wait for the reply to finish first"); return; }
    const ov = $("#call");
    let ctx, stream;
    try {
      ctx = new (window.AudioContext || window.webkitAudioContext)();
      await ctx.resume();
      stream = await navigator.mediaDevices.getUserMedia({ audio: MIC_TRIES[0] });
    } catch (err) {
      if (ctx) ctx.close();
      toast(location.protocol === "https:" || location.hostname === "127.0.0.1" || location.hostname === "localhost"
        ? "Stotle needs the microphone for a call" : "Calls need the secure (https) address");
      return;
    }
    // continue the open chat, or start a fresh one for the call
    if (!S.chat || !S.chat.messages.length) {
      const d = new Date();
      S.chat = { id: uid(), title: "📞 Call · " + d.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" }), messages: [], created: Date.now() / 1000 };
      history.replaceState(null, "", `/#${S.chat.id}`);
      setTitle();
    }
    await saveChat();
    Object.assign(CALL, { on: true, ctx, stream, micTry: 0, zeroRun: 0, micAlive: false, retrying: false, chatId: S.chat.id, muted: false, speaking: false, segment: null, sil: 0, above: 0,
      floor: 0.004, pre: [], turn: null, queue: [], nextAt: 0, playing: 0, t0: Date.now(), lastBot: "", lastYou: "" });
    ov.classList.remove("hidden"); document.body.classList.add("in-call");
    $("#capYou").textContent = ""; $("#capBot").textContent = "";
    setCallState(S.engine.state === "ready" ? "listen" : "wake");
    if (S.engine.state !== "ready") api("/api/engine/wake", { method: "POST" }).catch(() => {});
    try { CALL.lock = await navigator.wakeLock?.request("screen"); } catch {}
    CALL.timer = setInterval(() => {
      const s = Math.floor((Date.now() - CALL.t0) / 1000);
      $("#callTimer").textContent = `${Math.floor(s / 60)}:${String(s % 60).padStart(2, "0")}`;
      if (CALL.state === "wake" && S.engine.state === "ready") setCallState("listen");
    }, 500);
    // playback chain with a level meter for the orb
    CALL.out = ctx.createGain(); CALL.outMeter = ctx.createAnalyser(); CALL.outMeter.fftSize = 512;
    CALL.out.connect(CALL.outMeter); CALL.outMeter.connect(ctx.destination);
    // microphone -> 16 kHz frames (AudioWorklet, or the older ScriptProcessor where that is not available)
    CALL.diag = { frames: 0, max: 0, sum: 0, thr: 0, sent: 0, raw: 0, mode: "", errors: [] };
    startDiag(ctx, stream);
    const ratio = ctx.sampleRate / 16000;
    let acc = [], pos = 0;
    const feed = (x) => {
      CALL.diag.raw += x.length;
      while (pos < x.length) { acc.push(x[Math.floor(pos)]); pos += ratio; }
      pos -= x.length;
      while (acc.length >= 320) { onFrame(Float32Array.from(acc.slice(0, 320))); acc = acc.slice(320); }
    };
    CALL.src = ctx.createMediaStreamSource(stream);
    const sink = ctx.createGain(); sink.gain.value = 0; sink.connect(ctx.destination);   // keeps the capture node running
    try {
      if (!ctx.audioWorklet) throw new Error("no AudioWorklet");
      const url = URL.createObjectURL(new Blob([WORKLET], { type: "application/javascript" }));
      await ctx.audioWorklet.addModule(url);
      CALL.node = new AudioWorkletNode(ctx, "stotle-cap");
      CALL.node.port.onmessage = (e) => feed(e.data);
      CALL.diag.mode = "worklet";
    } catch (err) {
      CALL.diag.errors.push("worklet: " + (err.message || err));
      CALL.node = ctx.createScriptProcessor(2048, 1, 1);
      CALL.node.onaudioprocess = (e) => feed(e.inputBuffer.getChannelData(0).slice(0));
      CALL.diag.mode = "script";
    }
    CALL.src.connect(CALL.node);
    CALL.node.connect(sink);
  }

  function startDiag(ctx, stream) {
    CALL.track = stream.getAudioTracks()[0];
    let warned = false;
    CALL.diagTimer = setInterval(() => {
      const tr = CALL.track;
      const D = CALL.diag, st = tr ? tr.getSettings() : {};
      const rep = { mode: D.mode, errors: D.errors, raw: D.raw, sr: ctx.sampleRate, ctx: ctx.state, track: tr && tr.readyState, muted: tr && tr.muted, enabled: tr && tr.enabled,
        label: tr && tr.label, ec: st.echoCancellation, ns: st.noiseSuppression, agc: st.autoGainControl, frames: D.frames,
        avg: +(D.sum / Math.max(1, D.frames)).toFixed(5), max: +D.max.toFixed(5), floor: +CALL.floor.toFixed(5), thr: +D.thr.toFixed(5),
        state: CALL.state, turns: D.sent, micTry: CALL.micTry, ua: navigator.userAgent.slice(0, 90) };
      fetch("/api/call/diag", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(rep) }).catch(() => {});
      if (!warned && CALL.state !== "muted" && CALL.micTry >= MIC_TRIES.length - 1 && (D.frames === 0 || D.max < 0.0005)) {
        warned = true;
        $("#callState").textContent = D.frames === 0 ? "No sound is reaching Stotle" : "Your microphone is silent";
      }
      if (ctx.state === "suspended") ctx.resume().catch(() => {});
      D.frames = 0; D.max = 0; D.sum = 0; D.raw = 0;
    }, 3000);
  }

  function setCallState(st) {
    CALL.state = st;
    const words = { wake: "Waking Stotle up…", listen: "Listening", you: "Listening…", think: "Thinking…", talk: "Speaking", muted: "Muted" };
    $("#callState").textContent = words[st] || "";
    $("#call").dataset.state = st;
  }

  function onFrame(f) {
    if (!CALL.on || CALL.muted) return;
    let sum = 0; for (let i = 0; i < f.length; i++) sum += f[i] * f[i];
    const rms = Math.sqrt(sum / f.length);
    CALL.inLevel = rms;
    if (rms > 0) CALL.micAlive = true;
    else if (!CALL.micAlive && ++CALL.zeroRun === 125) retryMic();   // 2.5 s of pure silence from a mic that never gave sound
    const talking = CALL.playing > 0;
    if (!CALL.speaking) CALL.floor = Math.min(0.03, Math.max(0.0008, CALL.floor * 0.985 + rms * 0.015));
    const thr = Math.max(talking ? 0.02 : 0.005, CALL.floor * (talking ? 4 : 2.6));
    const D = CALL.diag; D.frames++; D.max = Math.max(D.max, rms); D.sum += rms; D.thr = thr;
    if (!CALL.speaking) {
      CALL.pre.push(f); if (CALL.pre.length > 15) CALL.pre.shift();      // 300 ms kept from before you started
      CALL.above = rms > thr ? CALL.above + 1 : 0;
      if (CALL.above >= (talking ? 5 : 3)) {                              // you started talking
        CALL.speaking = true; CALL.segment = [...CALL.pre]; CALL.sil = 0; CALL.voiced = CALL.above;
        if (talking || CALL.turn) interrupt();
        setCallState("you");
      }
      return;
    }
    CALL.segment.push(f);
    if (rms > thr * 0.7) { CALL.sil = 0; CALL.voiced++; } else CALL.sil++;
    const n = CALL.segment.length;
    if (CALL.sil >= 28 || n >= 1500) {                                   // 0.56 s of quiet (or 30 s) ends the turn
      CALL.speaking = false;
      const seg = CALL.segment; CALL.segment = null; CALL.pre = [];
      if (CALL.voiced < 12) { setCallState(CALL.playing ? "talk" : "listen"); return; }   // a cough or a click
      const pcm = new Int16Array(seg.length * 320);
      seg.forEach((fr, k) => { for (let i = 0; i < 320; i++) pcm[k * 320 + i] = Math.max(-32768, Math.min(32767, fr[i] * 32767)); });
      sendTurn(pcm);
    }
  }

  function interrupt() {
    if (CALL.turn) { CALL.turn.abort(); CALL.turn = null; }
    for (const s of CALL.queue) { try { s.stop(); } catch {} }
    CALL.queue = []; CALL.playing = 0; CALL.nextAt = 0;
  }

  async function sendTurn(pcm) {
    CALL.diag && CALL.diag.sent++;
    const ctl = new AbortController();
    CALL.turn = ctl;
    setCallState("think");
    let bot = "";
    try {
      const r = await fetch(`/api/call/turn?chat=${encodeURIComponent(CALL.chatId)}&voice=${encodeURIComponent(S.settings.voice || "ava")}`,
        { method: "POST", body: pcm.buffer, signal: ctl.signal, headers: { "Content-Type": "application/octet-stream" } });
      const reader = r.body.getReader(), dec = new TextDecoder();
      let buf = "";
      while (true) {
        const { value, done } = await reader.read();
        if (done) break;
        buf += dec.decode(value, { stream: true });
        let k;
        while ((k = buf.indexOf("\n")) >= 0) {
          const line = buf.slice(0, k); buf = buf.slice(k + 1);
          if (!line.trim() || CALL.turn !== ctl) continue;
          const ev = JSON.parse(line);
          if (ev.t === "heard") {
            if (!ev.text) { setCallState("listen"); continue; }
            $("#capYou").textContent = ev.text; $("#capBot").textContent = "";
          } else if (ev.t === "waking") setCallState("wake");
          else if (ev.t === "text") { bot += ev.c; $("#capBot").textContent = bot; }
          else if (ev.t === "audio") playChunk(ev.wav, ctl);
          else if (ev.t === "error") toast(ev.v);
        }
      }
    } catch (err) {
      if (err.name !== "AbortError") toast("The call lost its connection to Stotle");
    }
    if (CALL.turn === ctl) { CALL.turn = null; if (!CALL.playing && !CALL.speaking) setCallState("listen"); }
  }

  async function playChunk(b64, ctl) {
    const bin = atob(b64), bytes = new Uint8Array(bin.length);
    for (let i = 0; i < bin.length; i++) bytes[i] = bin.charCodeAt(i);
    // decode in order: chunks arrive in order, and each waits for the one before it
    const prev = CALL.decodeChain || Promise.resolve();
    const job = prev.then(() => CALL.ctx.decodeAudioData(bytes.buffer)).catch(() => null);
    CALL.decodeChain = job;
    const audio = await job;
    if (!audio || !CALL.on || ctl.signal.aborted || CALL.speaking) return;
    const src = CALL.ctx.createBufferSource();
    src.buffer = audio; src.connect(CALL.out);
    const at = Math.max(CALL.ctx.currentTime + 0.02, CALL.nextAt);
    src.start(at); CALL.nextAt = at + audio.duration;
    CALL.queue.push(src); CALL.playing++;
    setCallState("talk");
    src.onended = () => {
      CALL.queue = CALL.queue.filter((x) => x !== src);
      CALL.playing = Math.max(0, CALL.playing - 1);
      if (!CALL.playing && !CALL.turn && !CALL.speaking && CALL.on) setCallState(CALL.muted ? "muted" : "listen");
    };
  }

  function animateOrb() {
    if (!CALL.on) return;
    let lvl = 0;
    if (CALL.state === "talk" && CALL.outMeter) {
      const a = new Uint8Array(CALL.outMeter.fftSize); CALL.outMeter.getByteTimeDomainData(a);
      let s = 0; for (const v of a) s += (v - 128) * (v - 128); lvl = Math.min(1, Math.sqrt(s / a.length) / 28);
    } else if (CALL.state === "you") lvl = Math.min(1, (CALL.inLevel || 0) * 14);
    else if (CALL.state === "listen") lvl = Math.min(0.6, (CALL.inLevel || 0) * 25);
    CALL.lvl = (CALL.lvl || 0) * 0.7 + lvl * 0.3;
    $("#callOrb").style.setProperty("--lvl", CALL.lvl.toFixed(3));
    requestAnimationFrame(animateOrb);
  }

  async function endCall() {
    if (!CALL.on) return;
    CALL.on = false;
    try { interrupt(); } catch {}
    clearInterval(CALL.timer); clearInterval(CALL.diagTimer);
    try { CALL.node && CALL.node.disconnect(); CALL.src && CALL.src.disconnect(); } catch {}
    try { CALL.stream.getTracks().forEach((t) => t.stop()); } catch {}
    try { await CALL.ctx.close(); } catch {}
    try { CALL.lock && CALL.lock.release(); } catch {}
    $("#call").classList.add("hidden"); document.body.classList.remove("in-call");
    await sleep(300);
    await openChat(CALL.chatId);
    loadList();
  }

  $("#callBtn").onclick = $("#callTop").onclick = () => startCall().catch((err) => {
    if (CALL.on) endCall().catch(() => {});
    const msg = String((err && err.message) || err);
    $("#callState").textContent = "Couldn't start the microphone: " + msg;
    fetch("/api/call/diag", { method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ fatal: msg, stack: String(err && err.stack || "").slice(0, 300), ua: navigator.userAgent.slice(0, 90) }) }).catch(() => {});
  });
  $("#callEnd").onclick = endCall;
  $("#callMute").onclick = () => {
    CALL.muted = !CALL.muted;
    CALL.stream.getAudioTracks().forEach((t) => (t.enabled = !CALL.muted));
    $("#callMute").classList.toggle("on", CALL.muted);
    $("#callMute use").setAttribute("href", CALL.muted ? "#i-micoff" : "#i-mic");
    if (CALL.muted) { CALL.speaking = false; CALL.segment = null; setCallState("muted"); } else setCallState(CALL.playing ? "talk" : "listen");
  };
  document.addEventListener("keydown", (e) => { if (e.key === "Escape" && CALL.on) endCall(); });

  // Leaving a call open in the background keeps the headset in "call mode" for Chrome, which blocks
  // real phone calls on Bluetooth earbuds. End it when the page closes or stays hidden for 15 s.
  window.addEventListener("pagehide", () => { if (CALL.on) endCall().catch(() => {}); });
  document.addEventListener("freeze", () => { if (CALL.on) endCall().catch(() => {}); });
  document.addEventListener("visibilitychange", () => {
    clearTimeout(CALL.hideTimer);
    if (document.visibilityState === "hidden" && CALL.on) CALL.hideTimer = setTimeout(() => { if (CALL.on && document.hidden) endCall().catch(() => {}); }, 15000);
    if (document.visibilityState === "visible") {
      refreshStatus();
      if (S.runCtl) S.runCtl.abort();          // the watcher reconnects and catches up
      else if (!S.busy) { loadList(); if (S.chat && S.chat.messages.length) api(`/api/chats/${S.chat.id}`).then((c) => {
        if (!S.busy && S.chat && S.chat.id === c.id) { S.chat = c; renderThread(); resumeIfStreaming(); } }).catch(() => {}); }
    }
  });
  boot();
})();
