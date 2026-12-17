const cacheName = 'exam-arc-app-v2';
const cachePrefix = 'exam-arc-app-';
const scope = self.registration.scope;
const assets = [
  './', './styles.css', './manifest.webmanifest', './assets/hero-book.jpg', './assets/app-192.png', './assets/app-512.png',
  './js/app.mjs', './js/audio.mjs', './js/bank.mjs', './js/dashboard.mjs', './js/glossary.mjs',
  './js/icons.mjs', './js/language.mjs', './js/lesson.mjs', './js/speech.mjs', './js/study.mjs',
  './js/translations.mjs',
].map(path => new URL(path, scope).href);

self.addEventListener('install', event => {
  event.waitUntil(caches.open(cacheName).then(cache => cache.addAll(assets)));
});

self.addEventListener('activate', event => {
  event.waitUntil((async () => {
    const names = await caches.keys();
    await Promise.all(names.filter(name => name !== cacheName && name.startsWith(cachePrefix)).map(name => caches.delete(name)));
    await self.clients.claim();
  })());
});

self.addEventListener('fetch', event => {
  const { request } = event;
  if (request.method !== 'GET') return;
  const address = new URL(request.url);
  const navigation = request.mode === 'navigate' && address.origin + address.pathname === scope;
  if (!navigation && !assets.includes(request.url)) return;
  event.respondWith((async () => {
    const cache = await caches.open(cacheName);
    try {
      return await fetch(request);
    } catch {
      return (await cache.match(navigation ? scope : request.url)) ?? Response.error();
    }
  })());
});
