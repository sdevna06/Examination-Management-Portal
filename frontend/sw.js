/* Service worker: makes the app installable (Add to Home Screen) and keeps the shell available offline.
   API calls are never cached, so data is always live and private. */
const CACHE = 'emp-shell-v1';
const SHELL = ['/', '/src/style.css', '/src/main.js', '/src/api.js', '/src/store.js',
  '/src/components/ui.js', '/src/components/Auth.js', '/src/components/Profile.js', '/src/components/Notifications.js',
  '/src/components/admin.js', '/src/components/examiner.js', '/src/components/student.js', '/manifest.webmanifest', '/icons/icon-192.png'];

self.addEventListener('install', (e) => {
  e.waitUntil(caches.open(CACHE).then((c) => c.addAll(SHELL)).then(() => self.skipWaiting()));
});

self.addEventListener('activate', (e) => {
  e.waitUntil(caches.keys().then((keys) => Promise.all(keys.filter((k) => k !== CACHE).map((k) => caches.delete(k))))
    .then(() => self.clients.claim()));
});

self.addEventListener('fetch', (e) => {
  const req = e.request;
  const url = new URL(req.url);
  if (req.method !== 'GET' || url.pathname.startsWith('/api/')) return;  // network only for data
  e.respondWith(
    fetch(req).then((res) => {  // network first, fall back to cache when offline
      if (res.ok && (url.origin === location.origin || url.hostname.endsWith('jsdelivr.net') || url.hostname === 'unpkg.com' || url.hostname.includes('googleapis') || url.hostname.includes('gstatic'))) {
        const copy = res.clone();
        caches.open(CACHE).then((c) => c.put(req, copy));
      }
      return res;
    }).catch(() => caches.match(req).then((hit) => hit || caches.match('/')))
  );
});
