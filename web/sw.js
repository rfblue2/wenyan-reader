// build.py prepends the asset digests and bundle paths. Keep storage isolated
// from other project sites sharing the same github.io origin.
const scope = self.registration.scope;
const store = 'wenyan:' + scope;
const key = path => new URL(path + '?v=' + assets[path], scope).href;

async function install() {
  const cache = await caches.open(store);
  for (const [path, expected] of Object.entries(assets)) {
    const url = key(path);
    if (await cache.match(url)) continue;
    const response = await fetch(url, {cache: 'no-store'});
    if (!response.ok) throw new Error(path);
    // A CDN can serve the previous release briefly. Keep the old worker in
    // control until every file in this release is present and verified.
    const hash = await crypto.subtle.digest('SHA-256', await response.clone().arrayBuffer());
    const actual = Array.from(new Uint8Array(hash), b => b.toString(16).padStart(2, '0')).join('');
    if (actual !== expected) throw new Error('Version mismatch: ' + path);
    await cache.put(url, response);
  }
}

self.addEventListener('install', event => event.waitUntil(install()));
self.addEventListener('message', event => {
  if (event.data === 'update') event.waitUntil(self.skipWaiting());
});
self.addEventListener('activate', event => event.waitUntil((async () => {
  const cache = await caches.open(store);
  const keep = new Set(Object.keys(assets).map(key));
  for (const request of await cache.keys()) {
    if (!keep.has(request.url)) await cache.delete(request);
  }
  await self.clients.claim();
})()));

async function unpack(cache, name) {
  const response = await cache.match(key(name));
  const stream = response.body.pipeThrough(new DecompressionStream('gzip'));
  return new Response(stream).json();
}

// Retain at most the indexes and the most recently opened chapter in memory.
let indexes, chapter, last;
async function serve(path, request) {
  try {
    const cache = await caches.open(store);
    if (assets[path]) return await cache.match(key(path)) || fetch(request);
    const group = path.split('/').slice(0, 5).join('/');
    let files;
    if (bundles[group]) {
      if (last !== group) {
        last = group;
        chapter = unpack(cache, bundles[group]);
      }
      files = await chapter;
    } else {
      indexes ??= unpack(cache, bundles.indexes);
      files = await indexes;
    }
    if (Object.hasOwn(files, path)) return Response.json(files[path]);
  } catch {
    // Storage may have been evicted. Ordinary online reading still works.
    last = indexes = chapter = undefined;
  }
  return fetch(request);
}

self.addEventListener('fetch', event => {
  const req = event.request;
  if (req.method !== 'GET' || !req.url.startsWith(scope)) return;
  const path = req.url.slice(scope.length).split(/[?#]/)[0] || 'index.html';
  if (Object.hasOwn(assets, path) || (path.startsWith('content/') && path.endsWith('.json'))) {
    event.respondWith(serve(path, req));
  }
});
