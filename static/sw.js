const CACHE_NAME = 'tasky-static-v3';
const STATIC_ASSETS = [
  '/static/css/style.css',
  '/static/js/script.js',
  '/static/manifest.json',
  '/static/icons/icon.svg',
];

let _swTimerId = null;

self.addEventListener('message', (event) => {
  const data = event.data || {};
  if (data.type === 'SCHEDULE_TIMER') {
    if (_swTimerId) clearTimeout(_swTimerId);
    const delay = Math.max(0, (Number(data.endAt) || 0) - Date.now());
    _swTimerId = setTimeout(() => {
      _swTimerId = null;
      self.registration.showNotification(data.title || 'Tasky Focus Timer', {
        body: data.body || 'Session complete! Take a short break.',
        icon: '/static/icons/icon.svg',
        badge: '/static/icons/icon.svg',
        tag: 'tasky-focus-timer',
        renotify: true,
      }).catch(() => {});
    }, delay);
  } else if (data.type === 'CANCEL_TIMER') {
    if (_swTimerId) {
      clearTimeout(_swTimerId);
      _swTimerId = null;
    }
  }
});

self.addEventListener('notificationclick', (event) => {
  event.notification.close();
  event.waitUntil(
    self.clients.matchAll({ type: 'window', includeUncontrolled: true }).then((clients) => {
      for (const client of clients) {
        if ('focus' in client) return client.focus();
      }
      if (self.clients.openWindow) return self.clients.openWindow('/dashboard');
    })
  );
});

self.addEventListener('install', (event) => {
  event.waitUntil(
    caches.open(CACHE_NAME).then((cache) => cache.addAll(STATIC_ASSETS)).catch(() => {})
  );
  self.skipWaiting();
});

self.addEventListener('activate', (event) => {
  event.waitUntil(
    caches.keys().then((keys) =>
      Promise.all(keys.filter((k) => k !== CACHE_NAME).map((k) => caches.delete(k)))
    )
  );
  self.clients.claim();
});

self.addEventListener('fetch', (event) => {
  const { request } = event;
  if (request.method !== 'GET') return;

  const url = new URL(request.url);
  if (url.origin !== self.location.origin) return;

  // Cache-first only for static assets; always network for dynamic HTML/API
  if (url.pathname.startsWith('/static/')) {
    event.respondWith(
      caches.match(request).then(
        (cached) =>
          cached ||
          fetch(request).then((response) => {
            if (response && response.ok) {
              const copy = response.clone();
              caches.open(CACHE_NAME).then((cache) => cache.put(request, copy));
            }
            return response;
          })
      )
    );
  }
});
