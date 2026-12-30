// Giữ sẵn trang và thư viện để mở được khi không có mạng. Có mạng thì luôn lấy bản mới.
const CACHE = 'reader-1';
self.addEventListener('install', () => self.skipWaiting());
self.addEventListener('activate', event => event.waitUntil(clients.claim()));
self.addEventListener('fetch', event => {
  if (event.request.method !== 'GET' || !/^https:/.test(event.request.url)) return;
  event.respondWith(fetch(event.request).then(response => {
    if (response.ok || response.type === 'opaque') {
      const copy = response.clone();
      caches.open(CACHE).then(cache => cache.put(event.request, copy));
    }
    return response;
  }).catch(() => caches.match(event.request)));
});
