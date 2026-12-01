/* Service worker for the hosted (GitHub Pages) copy of the archive.
 *
 * GitHub Pages serves every file with a 10-minute cache lifetime. The shell and
 * lazy-loaded scripts/styles are therefore cached here with stale-while-revalidate,
 * while content-addressed assets under assets/ stay cache-first. Bump SHELL_CACHE
 * when a deployment changes un-hashed files.
 * The offline file:// build never registers this worker.
 */
'use strict';
const SHELL_CACHE = 'socwiki-shell-v2';
const ASSET_CACHE = 'socwiki-assets-v2';
const SHELL_FILES = [
  './', './index.html',
  './styles.css', './refinements.css', './character-ui.css',
  './infographic.css', './updates-search.css', './sentence-mechanics.css',
  './nav-config.js', './data/image-variants.js', './perf-core.js',
  './data/pinyin.js', './catalog-core.js', './data/index.meta.js', './app.js',
];
const HASHED = /\/(?:[0-9a-f]{16,}|range-[0-9a-f]+|sprite-[0-9a-f]+)\.(?:webp|png|jpe?g|gif|svg)$/i;

self.addEventListener('install', event => {
  event.waitUntil((async () => {
    const cache = await caches.open(SHELL_CACHE);
    await cache.addAll(SHELL_FILES);
    await self.skipWaiting();
  })());
});

self.addEventListener('activate', event => {
  event.waitUntil((async () => {
    const keep = new Set([SHELL_CACHE, ASSET_CACHE]);
    for (const name of await caches.keys()) {
      if (name.startsWith('socwiki-') && !keep.has(name)) await caches.delete(name);
    }
    await self.clients.claim();
  })());
});

self.addEventListener('fetch', event => {
  const req = event.request;
  if (req.method !== 'GET' || req.headers.has('range')) return;
  const url = new URL(req.url);
  if (url.origin !== self.location.origin) return;

  const isAsset = url.pathname.includes('/assets/');
  const isShellable = req.mode === 'navigate' || /\.(?:js|css|html)$/i.test(url.pathname);
  if (!isAsset && !isShellable) return;

  event.respondWith((async () => {
    const cacheName = isAsset ? ASSET_CACHE : SHELL_CACHE;
    const cache = await caches.open(cacheName);
    const hit = await cache.match(req, {ignoreSearch: req.mode === 'navigate'});
    const refresh = fetch(req).then(res => {
      if (res.ok && res.type === 'basic') cache.put(req, res.clone()).catch(() => {});
      return res;
    });

    if (hit) {
      if (isAsset ? !HASHED.test(url.pathname) : true) event.waitUntil(refresh.catch(() => {}));
      return hit;
    }
    try {
      return await refresh;
    } catch (error) {
      if (req.mode === 'navigate') {
        const fallback = await cache.match('./index.html');
        if (fallback) return fallback;
      }
      throw error;
    }
  })());
});
