/* المنارة — ما يجعل التطبيق موجودًا على جهاز الطالب.
 *
 * The school's wifi is bad. Without this, every student who opens the exam
 * page waits for it to arrive over that wifi, and if the wifi is down at that
 * moment they cannot start at all — the answers they have not typed yet are
 * not the problem, the page is.
 *
 * So the page is kept on the device after the first visit and opened from
 * there. What is cached is the shell only: the HTML, the stylesheet, the
 * script, the icons. A student's paper, answers and marks are never cached —
 * they are the live state of an exam, and a stale copy of a mark is worse
 * than no copy.
 */
const VERSION = 'mnr-v1';
const SHELL = [
  '/exam',
  '/static/mnr-shell.css',
  '/static/mnr.js',
  '/static/icons/icon-192.png',
  '/static/icons/icon-512.png',
  '/static/manifest.webmanifest',
];

self.addEventListener('install', e => {
  // addAll fails whole if one file 404s, which would leave no cache at all;
  // take them one at a time so a missing icon cannot cost us the page.
  e.waitUntil(caches.open(VERSION).then(c =>
    Promise.all(SHELL.map(u => c.add(u).catch(() => null)))
  ).then(() => self.skipWaiting()));
});

self.addEventListener('activate', e => {
  e.waitUntil(
    caches.keys()
      .then(keys => Promise.all(keys.filter(k => k !== VERSION).map(k => caches.delete(k))))
      .then(() => self.clients.claim())
  );
});

self.addEventListener('fetch', e => {
  const req = e.request;
  if (req.method !== 'GET') return;                  // answers go to the network
  const url = new URL(req.url);
  if (url.origin !== self.location.origin) return;
  if (url.pathname.startsWith('/api/')) return;      // never serve a stale mark

  e.respondWith(
    caches.match(req).then(hit => {
      // Serve from the device at once, then quietly refresh the copy. The
      // student never waits on the wifi, and the next open has the newest
      // version. A failed refresh is not an error: it is the usual case here.
      const live = fetch(req).then(res => {
        if (res && res.ok) {
          const copy = res.clone();
          caches.open(VERSION).then(c => c.put(req, copy));
        }
        return res;
      }).catch(() => hit);
      return hit || live;
    })
  );
});
