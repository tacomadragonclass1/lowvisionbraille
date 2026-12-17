// Service worker for the offline copy (offline/). tools/build_offline.py
// prepends VERSION and ASSETS ([path relative to this file, sha256[:16]]).
//
// Install: every asset is stored in a cache named for this version. A file
// whose hash matches one already stored by an older version is copied across,
// not fetched again. A fetched file is checked against its hash; a mismatch
// (a CDN still serving the old copy right after a push) fails the install, so
// the previous version stays in charge and the next launch simply retries.
// The __complete__ marker is written LAST - the page's "Ready" pill reads it.
//
// Fetch: cache first. <audio> on Safari asks for byte ranges, and Safari will
// not play media from a service worker that ignores them, so Range requests
// get a proper 206 sliced from the stored file.

const CACHE = 'lvb-offline-' + VERSION;
const PREFIX = 'lvb-offline-';
const abs = p => new URL(p, self.location).href;
const MARKER = abs('__complete__');

async function sha16(buf) {
  const d = new Uint8Array(await crypto.subtle.digest('SHA-256', buf));
  return Array.from(d, b => b.toString(16).padStart(2, '0')).join('').slice(0, 16);
}

async function fromOlder(url, hash) {
  for (const k of await caches.keys()) {
    if (!k.startsWith(PREFIX) || k === CACHE) continue;
    const r = await (await caches.open(k)).match(url);
    if (r && r.headers.get('x-lvb-hash') === hash) return r;
  }
  return null;
}

async function store(cache, path, hash) {
  const url = abs(path);
  const have = await cache.match(url);
  if (have && have.headers.get('x-lvb-hash') === hash) return;
  const old = await fromOlder(url, hash);
  if (old) { await cache.put(url, old); return; }
  const res = await fetch(url + '?v=' + hash, { cache: 'reload' });
  if (!res.ok) throw new Error(path + ': HTTP ' + res.status);
  const buf = await res.arrayBuffer();
  const got = await sha16(buf);
  if (got !== hash) throw new Error(path + ': expected ' + hash + ', got ' + got);
  await cache.put(url, new Response(buf, { headers: {
    'Content-Type': res.headers.get('Content-Type') || 'application/octet-stream',
    'x-lvb-hash': hash,
  } }));
}

self.addEventListener('install', e => {
  e.waitUntil((async () => {
    const cache = await caches.open(CACHE);
    let i = 0;
    const worker = async () => { while (i < ASSETS.length) { const [p, h] = ASSETS[i++]; await store(cache, p, h); } };
    try {
      await Promise.all(Array.from({ length: 6 }, worker));
    } catch (err) {
      // Tell the page (it is not controlled yet on a first visit), then fail
      // the install. The page retries by registering again.
      for (const c of await self.clients.matchAll({ includeUncontrolled: true }))
        c.postMessage({ lvbError: String(err && err.message || err) });
      throw err;
    }
    await cache.put(MARKER, new Response(VERSION));
    await self.skipWaiting();
  })());
});

self.addEventListener('activate', e => {
  e.waitUntil((async () => {
    for (const k of await caches.keys())
      if (k.startsWith(PREFIX) && k !== CACHE) await caches.delete(k);
    await self.clients.claim();
  })());
});

async function ranged(res, header) {
  const buf = await res.arrayBuffer(), size = buf.byteLength;
  const m = /bytes=(\d*)-(\d*)/.exec(header || '');
  if (!m) return new Response(buf, { headers: res.headers });
  let start, end;
  if (m[1] === '') { start = Math.max(0, size - Number(m[2])); end = size - 1; }
  else { start = Number(m[1]); end = m[2] === '' ? size - 1 : Math.min(Number(m[2]), size - 1); }
  if (start >= size || start > end)
    return new Response(null, { status: 416, headers: { 'Content-Range': 'bytes */' + size } });
  return new Response(buf.slice(start, end + 1), { status: 206, headers: {
    'Content-Type': res.headers.get('Content-Type') || 'application/octet-stream',
    'Content-Range': `bytes ${start}-${end}/${size}`,
    'Content-Length': String(end - start + 1),
    'Accept-Ranges': 'bytes',
  } });
}

self.addEventListener('fetch', e => {
  const req = e.request;
  if (req.method !== 'GET') return;
  const url = new URL(req.url);
  if (url.origin !== self.location.origin) return;
  e.respondWith((async () => {
    let key = url.origin + url.pathname;
    if (key.endsWith('/')) key += 'index.html';
    const cache = await caches.open(CACHE);
    const hit = await cache.match(key);
    if (!hit) {
      try { return await fetch(req); }
      catch (err) { return new Response('Offline and not saved: ' + url.pathname, { status: 504 }); }
    }
    if (req.headers.has('range')) return ranged(hit, req.headers.get('range'));
    return hit;
  })());
});
