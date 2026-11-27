/* ═══════════════════════════════════════════════════════════════════════════
   UNI BLOOD — SERVICE WORKER (PROGRESSIVE WEB APP ENGINE)
   High-performance offline caching, asset resilience, and background sync
   ═══════════════════════════════════════════════════════════════════════════ */

const CACHE_VERSION = 'uniblood-v1.1.0';
const STATIC_CACHE = `${CACHE_VERSION}-static`;
const RUNTIME_CACHE = `${CACHE_VERSION}-runtime`;

const PRECACHE_ASSETS = [
  '/offline/',
  '/static/css/app.css',
  '/static/js/app.js',
  '/static/img/favicon-32.png',
  '/static/img/favicon-64.png',
  '/static/img/favicon.ico',
  '/static/img/icon-192.png',
  '/static/img/icon-512.png',
  '/static/img/icon-maskable.png',
  '/static/img/apple-touch-icon.png'
];

// 1. INSTALLATION: Precache shell & assets
self.addEventListener('install', (event) => {
  event.waitUntil(
    caches.open(STATIC_CACHE).then((cache) => {
      return cache.addAll(PRECACHE_ASSETS).catch((err) => {
        console.warn('[SW] Precache asset fetch failure:', err);
      });
    }).then(() => self.skipWaiting())
  );
});

// 2. ACTIVATION: Purge outdated caches
self.addEventListener('activate', (event) => {
  event.waitUntil(
    caches.keys().then((cacheNames) => {
      return Promise.all(
        cacheNames.map((name) => {
          if (!name.startsWith(CACHE_VERSION)) {
            console.log('[SW] Clearing old cache:', name);
            return caches.delete(name);
          }
        })
      );
    }).then(() => self.clients.claim())
  );
});

// 3. FETCH STRATEGY: Network-First for HTML, Stale-While-Revalidate for Static
self.addEventListener('fetch', (event) => {
  const { request } = event;
  const url = new URL(request.url);

  // Ignore non-GET requests, Django admin, admin-panel mutations/exports, and file downloads
  if (request.method !== 'GET') return;
  if (
    url.pathname.startsWith('/django-admin/') ||
    url.pathname.startsWith('/admin-panel/export/') ||
    url.pathname.includes('/export/') ||
    url.pathname.includes('/donation/') ||
    url.pathname.includes('/status/') ||
    url.pathname.startsWith('/logout/')
  ) {
    return;
  }

  // A. Navigation Requests (HTML Pages): Always fresh from server to ensure authentic CSRF tokens & session state
  if (request.mode === 'navigate') {
    event.respondWith(
      fetch(request).catch(async () => {
        const offlinePage = await caches.match('/offline/');
        return offlinePage || new Response('Offline', { status: 503, statusText: 'Service Unavailable' });
      })
    );
    return;
  }

  // B. Same-origin Static CSS/JS: Network-First so UI updates apply immediately, fallback to cache offline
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

  // C. External Fonts/CDN: Stale-While-Revalidate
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

  // C. Default: Network with Cache Fallback
  event.respondWith(
    fetch(request).catch(() => caches.match(request))
  );
});

// 4. MESSAGE EVENT: Support manual update triggers
self.addEventListener('message', (event) => {
  if (event.data && event.data.type === 'SKIP_WAITING') {
    self.skipWaiting();
  }
});

