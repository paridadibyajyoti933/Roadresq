// Network first; the last good copy of the app itself when there is no connection. API calls are never cached.
// shortcut: old files stay in the cache, change the name below if it grows too large.
const CACHE = "roadresq-1";

self.addEventListener("install", () => self.skipWaiting());
self.addEventListener("activate", (e) => e.waitUntil(self.clients.claim()));
self.addEventListener("fetch", (e) => {
  const url = new URL(e.request.url);
  if (e.request.method !== "GET" || url.origin !== location.origin || url.pathname.startsWith("/api")) return;
  e.respondWith((async () => {
    const cache = await caches.open(CACHE);
    try {
      const res = await fetch(e.request);
      if (res.ok) e.waitUntil(cache.put(e.request, res.clone()));
      return res;
    } catch (err) {
      // ignoreVary: module scripts send an Origin header, the copies stored by main.tsx were fetched without one.
      const hit = await cache.match(e.request.mode === "navigate" ? "/" : e.request, { ignoreVary: true });
      if (hit) return hit;
      throw err;
    }
  })());
});
