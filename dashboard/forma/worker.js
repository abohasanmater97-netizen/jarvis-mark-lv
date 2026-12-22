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
      .then((cache) =>
        cache.addAll(
          assets.map((url) => new Request(url, { cache: "reload" })),
        ),
      )
      .then(() => self.skipWaiting()),
  );
});
self.addEventListener("activate", (event) => {
  event.waitUntil(
    (async () => {
      // Retain the last complete build for lazy imports in an open editor.
      const old = (await caches.keys()).filter(
        (key) => key.startsWith(prefix) && key !== cacheName,
      );
      for (const key of old.slice(0, -1)) await caches.delete(key);
      await self.clients.claim();
    })(),
  );
});
self.addEventListener("fetch", (event) => {
  const req = event.request;
  if (req.method !== "GET") return;
  const path = new URL(req.url).pathname;
  if (["/privacy", "/delete-account", "/.well-known/assetlinks.json"].includes(path)) return;
  const url =
    req.mode === "navigate" && req.url.startsWith(self.registration.scope)
      ? root
      : req.url;
  if (!assets.includes(url)) {
    if (url.startsWith(root + "assets/")) {
      event.respondWith(
        (async () => {
          for (const key of await caches.keys()) {
            if (!key.startsWith(prefix) || key === cacheName) continue;
            const prior = await (await caches.open(key)).match(req);
            if (prior) return prior;
          }
          return fetch(req);
        })(),
      );
    }
    return;
  }
  event.respondWith(
    caches
      .open(cacheName)
      .then(async (cache) => (await cache.match(url)) || fetch(req)),
  );
});
