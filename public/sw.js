// paved:sw app=lobang-leh body=fccaa2a92df4 - generated from memory/tools/paved/sources/sw.js; edit there, then run: python memory/tools/paved/paved.py sync
// paved:app-begin (this app's own notes; kept verbatim by paved.py sync)
// Service worker config, read by the paved body below. CACHE stays a literal and
// stays first in the file: PWA-001 and PWA-012 read it. paved.py sync bumps its
// trailing number; bump it yourself when you change this region or a precached file.
const CACHE = 'lobang-v22';
// deals.json, details.json and vectors.json are NOT precached: CI rewrites them without a
// code deploy, so as ordinary GETs they go network first with the cached copy as fallback.
// app.js paints the cached deals.json at once on a cold launch (caches.match('./deals.json')).
// embed/ (the search model: vocab.txt + t/<k>.bin shards, ~16 MB in all, of which a query
// needs a few) is NOT precached either: `immutable` caches each file as it is fetched and
// keeps it. The model changes only with a CACHE bump here.
const PAVED_SW = {
  assets: ['./', './app.css', './app.js', './skin.js', './embed.js', './manifest.webmanifest', './icon-192.png',
    './fonts/PlusJakartaSans-latin.woff2', './fonts/BagelFatOne-latin.woff2',
    './stickers/restaurant.png', './stickers/bakery-dessert.png', './stickers/buffet.png',
    './stickers/hawker.png', './stickers/fast-food.png', './stickers/delivery.png',
    './stickers/coffee.png', './stickers/cafe.png', './stickers/bubble-tea.png',
    './stickers/bar-drinks.png', './stickers/grocery.png', './stickers/other.png',
    './stickers/birthday.png'],
  bypass: ['/api/'], // the digest's functions: never cached
  cacheHosts: [],
  immutable: ['/embed/'],
};

// Morning digest (api/digest.js): one notification a day, the 3 best new deals.
self.addEventListener('push', (e) => {
  let d = {};
  try { d = e.data ? e.data.json() : {}; } catch (err) { d = { body: e.data ? e.data.text() : '' }; }
  e.waitUntil(self.registration.showNotification(d.title || 'New lobangs today', {
    body: d.body || '',
    icon: './icon-192.png',
    badge: './icon-192.png',
    // One tag: a re-sent digest replaces the day's notification instead of stacking.
    tag: d.tag || 'lobang-digest',
    data: { url: d.url || './' }
  }));
});

self.addEventListener('notificationclick', (e) => {
  e.notification.close();
  e.waitUntil(
    self.clients.matchAll({ type: 'window', includeUncontrolled: true }).then((list) => {
      for (const c of list) {
        if (c.url.indexOf(self.registration.scope) === 0 && 'focus' in c) return c.focus();
      }
      return self.clients.openWindow((e.notification.data && e.notification.data.url) || './');
    })
  );
});
// paved:app-end
// Paved service worker (fleet audit B2, PAVED-ROAD phase 3).
//
// Config is the app region above:
//   const CACHE = 'app-v7';          // literal, first in the file: PWA-001/012 read it
//   const PAVED_SW = {
//     assets: ['./', 'app.js', ...], // precached; './' is the app document; a CDN file pinned
//                                    // by hash is ['https://cdn/x.js', 'sha384-...']
//     bypass: ['/api/'],             // path prefixes the worker never answers (default)
//     cacheHosts: [],                // cross-origin hosts served cache-first (versioned CDNs)
//     immutable: [],                 // same-origin path prefixes served cache-first, stored
//                                    // on first use, kept until CACHE changes (e.g. '/embed/')
//   };
// paved.py sync bumps the trailing number of CACHE whenever it rewrites this file.
// Bump it by hand when the region changes, or when a precached file changes.
//
// Three kinds of request, so a weak signal (lift, MRT) never holds a blank screen:
// 1. The app document: network first, but after DOC_TIMEOUT_MS the cached copy is
//    served. The network fetch keeps running and refreshes the cache for next time.
//    With nothing cached it waits for the network, however long that takes.
// 2. Precached assets: cache first, so first paint costs no round trips. The page and
//    its scripts must come from the same build, so when the document just fetched
//    differs from the cached one (a new deploy), assets go network first for
//    FRESH_WINDOW_MS. Without that, the first launch after a deploy pairs new HTML
//    with old JS.
// 3. Every other same-origin GET (data files): network first with the same timeout
//    and a cache fallback, exactly like the document. Never cache first: data
//    changes without a deploy. The one exception is an `immutable` prefix: files too
//    big to precache that change only with a CACHE bump (lobang-leh's search model).
// Pushes and notification clicks are app code: they live in the app region.
(function () {
  'use strict';
  const NAME = typeof CACHE === 'string' ? CACHE : 'paved-sw';
  const CFG = typeof PAVED_SW === 'object' && PAVED_SW ? PAVED_SW : {};
  const LIST = Array.isArray(CFG.assets) && CFG.assets.length ? CFG.assets : ['./'];
  const BYPASS = Array.isArray(CFG.bypass) ? CFG.bypass : ['/api/'];
  const HOSTS = Array.isArray(CFG.cacheHosts) ? CFG.cacheHosts : [];
  const IMMUTABLE = Array.isArray(CFG.immutable) ? CFG.immutable : [];
  const DOC_TIMEOUT_MS = 2500;
  const FRESH_WINDOW_MS = 60000;
  const SHELL = new URL('./', self.registration ? self.registration.scope : self.location.href).href;
  // An asset is a path, or [url, integrity] for a CDN file pinned by hash (fleetly's MapLibre).
  const urlOf = (a) => new URL(Array.isArray(a) ? a[0] : a, SHELL).href;
  // Only same-origin assets follow a new build; CDN files are versioned in their URL.
  const ASSET_URLS = new Set(LIST.map(urlOf)
    .filter((u) => u !== SHELL && new URL(u).origin === self.location.origin));
  let freshUntil = 0;

  self.addEventListener('install', (e) => {
    // One at a time: addAll() is all-or-nothing, and one 404 would leave no worker at all.
    // A pinned CDN file whose bytes changed fails its integrity check and is never stored.
    e.waitUntil(caches.open(NAME)
      .then((c) => Promise.all(LIST.map((a) => c.add(Array.isArray(a)
        ? new Request(a[0], { integrity: a[1] }) : a).catch(() => {}))))
      .then(() => self.skipWaiting()));
  });

  self.addEventListener('activate', (e) => {
    e.waitUntil(caches.keys()
      .then((ks) => Promise.all(ks.filter((k) => k !== NAME).map((k) => caches.delete(k))))
      .then(() => self.clients.claim()));
  });

  self.addEventListener('fetch', (e) => {
    const req = e.request;
    if (req.method !== 'GET') return;
    let url;
    try { url = new URL(req.url); } catch (err) { return; }
    if (url.origin !== self.location.origin) {
      if (HOSTS.indexOf(url.hostname) >= 0) e.respondWith(cacheFirst(req, true));
      return;
    }
    if (BYPASS.some((p) => url.pathname.startsWith(p))) return;
    if (isDocument(req)) {
      e.respondWith(raced(req, docKey(url), e, true));
      return;
    }
    const bare = url.origin + url.pathname;
    if (ASSET_URLS.has(bare)) {
      e.respondWith(Date.now() < freshUntil ? raced(req, null, e, false) : cacheFirst(req, false));
      return;
    }
    if (IMMUTABLE.some((p) => url.pathname.startsWith(p))) {
      e.respondWith(cacheFirst(req, false));
      return;
    }
    e.respondWith(raced(req, null, e, false));
  });

  function isDocument(req) {
    return req.mode === 'navigate' || (req.headers.get('accept') || '').indexOf('text/html') >= 0;
  }

  // Documents are stored without their query string, so ?dev=1 still finds the shell.
  function docKey(url) {
    const bare = url.origin + url.pathname;
    return bare === SHELL || bare + '/' === SHELL ? SHELL : bare;
  }

  // Cache.put throws on a redirected response, and an error page must never become the app.
  // `cdn` is true only for a cacheHosts file: a plain <script src> comes back 'opaque' (status
  // unreadable, stored as is), one with crossorigin/integrity comes back 'cors' (status
  // readable, so stored only when ok).
  function storable(res, cdn) {
    if (!res) return false;
    if (cdn && res.type === 'opaque') return true;
    return res.ok && !res.redirected && (res.type === 'basic' || (cdn && res.type === 'cors'));
  }

  function tag(res) {
    return res ? res.headers.get('etag') || res.headers.get('last-modified') : null;
  }

  async function cacheFirst(req, cdn) {
    const cache = await caches.open(NAME);
    const hit = await cache.match(req);
    if (hit) return hit;
    const res = await fetch(req);
    if (storable(res, cdn)) cache.put(req, res.clone()).catch(() => {});
    return res;
  }

  // Network first. After DOC_TIMEOUT_MS a cached copy wins the race instead; the fetch
  // carries on (held open by waitUntil) and stores what it gets. With no cached copy the
  // network is awaited to the end, and only its failure is an error.
  function raced(req, key, event, isDoc) {
    const cacheP = caches.open(NAME);
    const cached = () => cacheP.then((c) => (key ? c.match(key) : c.match(req))
      .then((hit) => hit || (key ? c.match(SHELL) : c.match(req, { ignoreSearch: true }))));
    const net = fetch(req);
    // The copy is taken here, before the response is handed to the page and read.
    const copyP = net.then((res) => (storable(res, false) ? res.clone() : null), () => null);
    // A new build? Compared on headers only, so the page is not held for the body.
    const checked = !isDoc ? Promise.resolve(false) : copyP.then(async (copy) => {
      if (!copy) return false;
      const old = await (await cacheP).match(key);
      const was = tag(old);
      if (old && was && was === tag(copy)) return false;
      freshUntil = Date.now() + FRESH_WINDOW_MS;
      return !!old;
    }).catch(() => false);
    const stored = Promise.all([copyP, checked]).then(async ([copy, newBuild]) => {
      if (!copy) return;
      const c = await cacheP;
      // The cached shell and its assets must stay one build. A new document is stored
      // only together with fresh copies of every precached asset; if any of them cannot
      // be fetched, nothing is stored, so the next launch sees a new build again. An
      // asset the new build answers with an error (a file it dropped) is just skipped.
      if (newBuild) {
        const fresh = await Promise.all([...ASSET_URLS].map((u) => fetch(u, { cache: 'no-cache' })
          .then((r) => [u, storable(r, false) ? r : null], () => null)));
        if (fresh.some((x) => !x)) return;
        await Promise.all(fresh.filter(([, r]) => r).map(([u, r]) => c.put(u, r)));
      }
      await c.put(key || req, copy);
    }).catch(() => {});
    event.waitUntil(stored);

    return new Promise((resolve, reject) => {
      let done = false;
      const finish = (fn, v) => { if (!done) { done = true; clearTimeout(timer); fn(v); } };
      const timer = setTimeout(() => {
        cached().then((hit) => { if (hit) finish(resolve, hit); }, () => {});
      }, DOC_TIMEOUT_MS);
      net.then((res) => {
        // A document waits for the build check above, so assets it asks for next see it.
        checked.then(() => finish(resolve, res));
      }, (err) => {
        cached().then((hit) => (hit ? finish(resolve, hit) : finish(reject, err)),
          () => finish(reject, err));
      });
    });
  }
})();
