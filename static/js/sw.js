/* ═══════════════════════════════════════════════════════════════════════════
   UNI BLOOD — SERVICE WORKER (PROGRESSIVE WEB APP ENGINE)
   ═══════════════════════════════════════════════════════════════════════════ */

const CACHE_VERSION = 'uniblood-v2.0.0';
const STATIC_CACHE = `${CACHE_VERSION}-static`;

const PRECACHE_ASSETS = [
  '/offline/',
  '/static/css/tokens.css',
  '/static/css/components.css',
  '/static/css/auth.css',
  '/static/css/workspace.css',
  '/static/js/app.js',
  '/static/img/favicon-32.png',
  '/static/img/favicon-64.png',
  '/static/img/favicon.ico',
  '/static/img/icon-192.png',
  '/static/img/icon-512.png',
  '/static/img/icon-maskable.png',
  '/static/img/apple-touch-icon.png'
];

self.addEventListener('install', (event) => {
  event.waitUntil(
    caches.open(STATIC_CACHE).then((cache) => {
      return cache.addAll(PRECACHE_ASSETS).catch(() => {});
    }).then(() => self.skipWaiting())
  );
});

self.addEventListener('activate', (event) => {
  event.waitUntil(
    caches.keys().then((cacheNames) => {
      return Promise.all(
        cacheNames.map((name) => {
          if (!name.startsWith(CACHE_VERSION)) {
            return caches.delete(name);
          }
        })
      );
    }).then(() => self.clients.claim())
  );
});

self.addEventListener('fetch', (event) => {
  const { request } = event;
  const url = new URL(request.url);

  if (request.method !== 'GET') return;
  if (
    url.pathname.startsWith('/django-admin/') ||
    url.pathname.startsWith('/admin-panel/export/') ||
    url.pathname.includes('/export/') ||
    url.pathname.includes('/donation/') ||
    url.pathname.startsWith('/logout/') ||
    url.pathname.startsWith('/language/')
  ) {
    return;
  }

  if (request.mode === 'navigate') {
    event.respondWith(
      fetch(request).catch(async () => {
        const offlinePage = await caches.match('/offline/');
        return offlinePage || new Response('Offline', { status: 503 });
      })
    );
    return;
  }

  if (url.pathname.startsWith('/static/')) {
    event.respondWith(
      fetch(request).then((networkResponse) => {
        if (networkResponse && networkResponse.status === 200) {
          const copy = networkResponse.clone();
          caches.open(STATIC_CACHE).then((cache) => cache.put(request, copy));
        }
        return networkResponse;
      }).catch(() => caches.match(request))
    );
    return;
  }

  const isExternalAsset = (
    url.hostname.includes('fonts.googleapis.com') ||
    url.hostname.includes('fonts.gstatic.com') ||
    url.hostname.includes('cdnjs.cloudflare.com')
  );
  if (isExternalAsset) {
    event.respondWith(
      caches.match(request).then((cachedResponse) => {
        const fetchPromise = fetch(request).then((networkResponse) => {
          if (networkResponse && networkResponse.status === 200) {
            const copy = networkResponse.clone();
            caches.open(STATIC_CACHE).then((cache) => cache.put(request, copy));
          }
          return networkResponse;
        }).catch(() => cachedResponse);
        return cachedResponse || fetchPromise;
      })
    );
    return;
  }

  event.respondWith(fetch(request).catch(() => caches.match(request)));
});
