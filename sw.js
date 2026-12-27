/* Pywel Codex web: works offline once opened; map tiles are kept as they are seen. */
const V = '202612262115';
const SHELL = ['./', 'index.html', 'app.css', 'vollkorn-latin.woff2', 'brush.webp', 'worn.webp', 'stone.webp', 'i18n.js', 'core.js', 'savefile.js', 'static.js', 'mapview.js', 'pages.js', 'items.js', 'manual.js', 'report.js', 'community.js', 'remote.js', 'app.js',
  'vendor/leaflet/leaflet.js', 'vendor/leaflet/leaflet.css', 'vendor/qrcode/qrcode.js', 'icon.svg'];
self.addEventListener('install', e => { self.skipWaiting(); e.waitUntil(caches.open('shell-' + V).then(c => c.addAll(SHELL)).catch(() => {})); });
self.addEventListener('activate', e => e.waitUntil(caches.keys().then(ks => Promise.all(ks.filter(k => !k.endsWith(V)).map(k => caches.delete(k)))).then(() => self.clients.claim())));
self.addEventListener('fetch', e => {
  const u = new URL(e.request.url);
  if (e.request.method !== 'GET' || u.origin !== location.origin) return;
  const tiles = /\/map\//.test(u.pathname), data = /\/data\//.test(u.pathname);
  const box = tiles ? 'map-' + V : data ? 'data-' + V : 'shell-' + V;
  if (tiles || data) {  // cache first: these only change with a new version
    e.respondWith(caches.open(box).then(c => c.match(e.request).then(hit => hit || fetch(e.request).then(r => { if (r.ok) c.put(e.request, r.clone()); return r; }))));
  } else {  // the app (the language files too): fresh when online, cached when not
    e.respondWith(fetch(e.request).then(r => { if (r.ok) caches.open(box).then(c => c.put(e.request, r.clone())); return r; }).catch(() => caches.match(e.request, { ignoreSearch: true })));
  }
});
