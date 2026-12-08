// Offline support: app shell cached; API is network-first with last-saved fallback.
const SHELL = "og-shell-v2", DATA = "og-data-v1";
const FILES = ["/", "/static/style.css", "/static/app.js", "/static/satcodec.js", "/static/icon.svg", "/static/manifest.json"];

self.addEventListener("install", (e) => {
  e.waitUntil(caches.open(SHELL).then((c) => c.addAll(FILES)));
  self.skipWaiting();
});
self.addEventListener("activate", (e) => {
  e.waitUntil(caches.keys().then((ks) => Promise.all(
    ks.filter((k) => ![SHELL, DATA].includes(k)).map((k) => caches.delete(k)))));
  self.clients.claim();
});
self.addEventListener("fetch", (e) => {
  const url = new URL(e.request.url);
  if (e.request.method !== "GET" || url.origin !== location.origin) return;
  if (url.pathname.startsWith("/api/")) {
    e.respondWith(fetch(e.request).then((r) => {
      const copy = r.clone();
      caches.open(DATA).then((c) => c.put(e.request, copy));
      return r;
    }).catch(() => caches.match(e.request, { ignoreSearch: false }).then((r) =>
      r || new Response(JSON.stringify({ error: "offline" }), { status: 503 }))));
  } else {
    e.respondWith(fetch(e.request).catch(() => caches.match(e.request)));
  }
});
