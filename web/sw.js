// Stotle's service worker: only for notifications (it does not cache or intercept anything).
self.addEventListener("install", () => self.skipWaiting());
self.addEventListener("activate", (e) => e.waitUntil(self.clients.claim()));

self.addEventListener("push", (e) => {
  let d = {};
  try { d = e.data.json(); } catch (_) {}
  e.waitUntil(self.registration.showNotification(d.title || "Stotle", {
    body: d.body || "", icon: "/brand/icon-192.png?v=4", badge: "/brand/badge-96.png?v=1",
    tag: d.tag || d.cid || "stotle", renotify: true, data: { cid: d.cid || "" },
  }));
});

// Clicking the pop-up brings Stotle forward on that chat (or opens it).
self.addEventListener("notificationclick", (e) => {
  e.notification.close();
  const cid = (e.notification.data && e.notification.data.cid) || "";
  e.waitUntil((async () => {
    const all = await self.clients.matchAll({ type: "window", includeUncontrolled: true });
    for (const c of all) { c.postMessage({ t: "open-chat", cid }); return c.focus(); }
    return self.clients.openWindow("/" + (cid ? "#" + cid : ""));
  })());
});
