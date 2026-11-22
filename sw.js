/* 내 혜택 알리미 서비스워커: 오프라인 캐시 + 백그라운드 알림 확인 */
importScripts('./logic.js');
const CACHE = 'hy-v2';
const SHELL = ['./', './index.html', './logic.js', './data.json', './manifest.webmanifest', './icon-192.png', './icon-512.png'];

self.addEventListener('install', e => {
  e.waitUntil(caches.open(CACHE).then(c => c.addAll(SHELL)).then(() => self.skipWaiting()));
});
self.addEventListener('activate', e => {
  e.waitUntil(caches.keys().then(ks => Promise.all(ks.filter(k => k !== CACHE).map(k => caches.delete(k)))).then(() => self.clients.claim()));
});
self.addEventListener('fetch', e => {
  const u = new URL(e.request.url);
  if (e.request.method !== 'GET' || u.origin !== location.origin) return;
  if (u.pathname.endsWith('data.json')) {
    e.respondWith(fetch(e.request).then(r => { const c = r.clone(); caches.open(CACHE).then(x => x.put('./data.json', c)); return r; }).catch(() => caches.match('./data.json')));
    return;
  }
  e.respondWith(caches.match(e.request, { ignoreSearch: true }).then(r => r || fetch(e.request)));
});

async function getData() {
  try { const r = await fetch('./data.json', { cache: 'no-store' }); if (r.ok) { const c = r.clone(); (await caches.open(CACHE)).put('./data.json', c); return r.json(); } } catch (e) {}
  const c = await caches.match('./data.json');
  return c ? c.json() : { items: [] };
}

async function runCheck() {
  const st = await HY.loadState();
  const data = await getData();
  const r = HY.alerts(st, data, new Date());
  await HY.kv.set('log', r.log);
  await HY.kv.set('seen', r.seen);
  for (const a of r.list) {
    await self.registration.showNotification(a.title, {
      body: a.body, tag: a.key, icon: './icon-192.png', badge: './icon-192.png',
      data: { url: './' + (a.id ? '#item-' + a.id : '#home') }
    });
  }
  return r.list.length;
}

self.addEventListener('periodicsync', e => { if (e.tag === 'hy-check') e.waitUntil(runCheck()); });
self.addEventListener('message', e => { if (e.data === 'check') e.waitUntil(runCheck()); });

/* 나중에 서버(GitHub Actions)에서 보내는 푸시도 받을 수 있게 준비 */
self.addEventListener('push', e => {
  let d = {}; try { d = e.data.json(); } catch (x) { d = { title: '내 혜택 알리미', body: e.data && e.data.text() }; }
  e.waitUntil(self.registration.showNotification(d.title || '내 혜택 알리미', { body: d.body || '', icon: './icon-192.png', data: { url: d.url || './' } }));
});

self.addEventListener('notificationclick', e => {
  e.notification.close();
  const url = (e.notification.data && e.notification.data.url) || './';
  e.waitUntil(self.clients.matchAll({ type: 'window', includeUncontrolled: true }).then(cs => {
    for (const c of cs) { if ('focus' in c) { c.navigate(url).catch(() => {}); return c.focus(); } }
    return self.clients.openWindow(url);
  }));
});
