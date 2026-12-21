// offline.mjs supplies the exact production files and their version.
const prefix = "forma:" + self.registration.scope + ":";
const cacheName = prefix + version;
// Some static hosts redirect /index.html to /. A cached redirected response
// cannot satisfy a browser navigation in offline mode.
const root = self.registration.scope;
const assets = files.map((path) =>
  path === "index.html" ? root : new URL(path, root).href,
);
self.addEventListener("install", (event) => {
  event.waitUntil(
    caches
      .open(cacheName)
      .then((cache) => cache.addAll(assets))
      .then(() => self.skipWaiting()),
  );
});
self.addEventListener("activate", (event) => {
  event.waitUntil(
    (async () => {
      for (const key of await caches.keys())
        if (key.startsWith(prefix) && key !== cacheName)
          await caches.delete(key);
      await self.clients.claim();
    })(),
  );
});
self.addEventListener("fetch", (event) => {
  const req = event.request;
  if (req.method !== "GET") return;
  const url =
    req.mode === "navigate" && req.url.startsWith(self.registration.scope)
      ? root
      : req.url;
  if (!assets.includes(url)) return;
  event.respondWith(
    caches
      .open(cacheName)
      .then(async (cache) => (await cache.match(url)) || fetch(req)),
  );
});
