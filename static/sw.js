// Mnemosyne v2 PWA Service Worker
const CACHE_NAME = 'mnemosyne-cache-v6.0';
const STATIC_ASSETS = [
  '/',
  '/static/style.css?v=5.6',
  '/static/dock.js?v=1.2',
  '/static/timetable.js?v=1.0',
  '/static/palette.js?v=1.0',
  '/static/script.js?v=6.0',
  '/static/manifest.json',
  '/static/icon.svg'
];

self.addEventListener('install', (event) => {
  event.waitUntil(
    caches.open(CACHE_NAME).then((cache) => {
      return cache.addAll(STATIC_ASSETS);
    })
  );
  self.skipWaiting();
});

self.addEventListener('activate', (event) => {
  event.waitUntil(
    caches.keys().then((keys) => {
      return Promise.all(
        keys.filter((key) => key !== CACHE_NAME).map((key) => caches.delete(key))
      );
    })
  );
  self.clients.claim();
});

self.addEventListener('fetch', (event) => {
  const url = new URL(event.request.url);

  // Dynamic API calls: Network-only (Never serve stale time-tracking data!)
  if (url.pathname.startsWith('/api') || url.pathname.startsWith('/analytics') || event.request.method !== 'GET') {
    return;
  }

  // Static assets: Network-first so updates are immediately live; fallback to cache when offline
  event.respondWith(
    fetch(event.request)
      .then((networkResponse) => {
        if (networkResponse && networkResponse.status === 200) {
          const resClone = networkResponse.clone();
          caches.open(CACHE_NAME).then((cache) => cache.put(event.request, resClone));
        }
        return networkResponse;
      })
      .catch(() => {
        return caches.match(event.request);
      })
  );
});

