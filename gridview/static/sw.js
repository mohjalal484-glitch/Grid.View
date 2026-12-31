const CACHE = 'grid-view-shell-v1';
self.addEventListener('install', event => event.waitUntil(caches.open(CACHE).then(cache => cache.addAll(['/static/style.css', '/static/location.js', '/static/icon.svg', '/static/manifest.webmanifest']))));
self.addEventListener('fetch', event => {
  const url = new URL(event.request.url);
  if (event.request.method !== 'GET' || url.pathname.startsWith('/admin/') || url.pathname.startsWith('/verification')) return;
  if (url.origin === self.location.origin && url.pathname.startsWith('/static/')) event.respondWith(caches.match(event.request).then(cached => cached || fetch(event.request)));
});
