// SW versión — solo cambia cuando cambia la LÓGICA de este archivo.
const CACHE_VERSION = 'v52-network-first';
const CACHE_NAME = 'truck-precision-' + CACHE_VERSION;

// Caché de tiles del mapa: independiente del ciclo de vida de la app.
// Cache-first porque los tiles son pesados y no cambian entre versiones.
const TILE_CACHE = 'tp-tiles-v1';
const TILE_MAX_ENTRIES = 1500;

// Install: activa inmediatamente sin pre-cachear nada
// (network-first no necesita precaché; el caché se llena en tiempo real).
self.addEventListener('install', (event) => {
  event.waitUntil(self.skipWaiting());
});

self.addEventListener('activate', (event) => {
  event.waitUntil(
    caches.keys()
      .then((names) => Promise.all(
        names
          .filter((n) => n !== CACHE_NAME && n !== TILE_CACHE)
          .map((n) => caches.delete(n))
      ))
      .then(() => caches.open(CACHE_NAME))
      .then((c) => c.keys().then((keys) => Promise.all(
        keys.filter((k) => { try { return !_isAppAsset(new URL(k.url)); } catch (e) { return true; } })
          .map((k) => c.delete(k))
      )))
      .catch(() => {})
      .then(() => self.clients.claim())
      .then(() => self.clients.matchAll({ includeUncontrolled: true, type: 'window' }))
      .then((clients) => clients.forEach((c) => c.postMessage({ type: 'SW_UPDATED' })))
  );
});

// ── Notificaciones HOS en segundo plano ──────────────────────────
const _hosNotifTimers = new Map();

function _showHosNotification(title, body, tag, icon) {
  return self.registration.showNotification(title || 'Truck Precision', {
    body: body || '',
    icon: icon || './icon-192.png',
    badge: './icon-192.png',
    tag: tag || 'hos-alert',
    renotify: true,
    vibrate: [300, 100, 300, 100, 300],
    requireInteraction: tag === 'rest-done',
    data: { url: './' }
  }).catch(() => {});
}

self.addEventListener('message', (event) => {
  const d = event.data || {};

  if (d.type === 'SKIP_WAITING') { self.skipWaiting(); return; }

  if (d.type === 'SCHEDULE_NOTIFICATION') {
    const delay = Math.max(0, d.delay || 0);
    const tag = d.tag || 'hos-alert';
    if (_hosNotifTimers.has(tag)) clearTimeout(_hosNotifTimers.get(tag));
    const id = setTimeout(() => {
      _hosNotifTimers.delete(tag);
      _showHosNotification(d.title, d.body, tag, d.icon);
    }, delay);
    _hosNotifTimers.set(tag, id);
    return;
  }

  if (d.type === 'HOS_ALERT') {
    _showHosNotification(d.title || 'Truck Precision', d.body, d.tag || 'hos-alert', d.icon);
    return;
  }

  if (d.type === 'CANCEL_REST_NOTIFICATIONS') {
    for (const [tag, id] of _hosNotifTimers) {
      if (tag.indexOf('rest-') === 0) { clearTimeout(id); _hosNotifTimers.delete(tag); }
    }
    self.registration.getNotifications().then((list) => {
      list.forEach((n) => { if (n.tag && n.tag.indexOf('rest-') === 0) n.close(); });
    }).catch(() => {});
    return;
  }
});

self.addEventListener('notificationclick', (event) => {
  event.notification.close();
  const url = (event.notification.data && event.notification.data.url) || './';
  event.waitUntil(
    self.clients.matchAll({ type: 'window', includeUncontrolled: true }).then((clients) => {
      for (const c of clients) {
        if ('focus' in c) return c.focus();
      }
      if (self.clients.openWindow) return self.clients.openWindow(url);
    })
  );
});

self.addEventListener('push', (event) => {
  let data = {};
  try { data = event.data ? event.data.json() : {}; }
  catch (e) { data = { body: event.data && event.data.text() }; }
  event.waitUntil(_showHosNotification(data.title, data.body, data.tag, data.icon));
});

// Archivos de la app que sí se guardan para usarla sin señal: los de este sitio
// y las librerías/fuentes que carga. Las respuestas de servicios (clima,
// búsquedas, rutas, Firebase...) NO se guardan: antes se guardaba todo y el
// espacio del teléfono crecía sin límite.
const ASSET_HOSTS = ['unpkg.com', 'cdnjs.cloudflare.com', 'cdn.jsdelivr.net', 'fonts.googleapis.com', 'fonts.gstatic.com'];
function _isAppAsset(url) {
  if (url.origin === self.location.origin) return true;
  if (ASSET_HOSTS.includes(url.hostname)) return true;
  return url.hostname === 'www.gstatic.com' && url.pathname.startsWith('/firebasejs/');
}
// Tiles de mapa (TomTom, OpenStreetMap, ArcGIS, Carto, OpenFreeMap).
const TILE_HOSTS = ['tile.openstreetmap.org', 'server.arcgisonline.com', 'basemaps.cartocdn.com', 'tiles.openfreemap.org'];
function _isTile(url) {
  if (url.hostname === 'api.tomtom.com') return url.pathname.startsWith('/map/') && url.pathname.includes('/tile');
  return TILE_HOSTS.some((h) => url.hostname === h || url.hostname.endsWith('.' + h));
}
// Con señal débil la red puede tardar muchísimo: si ya hay copia guardada,
// se espera la red como máximo este tiempo y luego se usa la copia.
const NET_WAIT_MS = 4000;

self.addEventListener('fetch', (event) => {
  const req = event.request;
  if (req.method !== 'GET') return;
  let url; try { url = new URL(req.url); } catch (e) { return; }
  if (url.protocol !== 'https:' && url.protocol !== 'http:') return;

  // ── Tiles del mapa → CACHE-FIRST (caché propio con tope) ──────────
  // Son pesados, no cambian, y son críticos para usar el mapa sin señal.
  if (_isTile(url)) {
    event.respondWith(
      caches.open(TILE_CACHE).then((cache) =>
        cache.match(req).then((cached) => {
          if (cached) return cached;
          return fetch(req).then((res) => {
            if (res && (res.status === 200 || res.type === 'opaque')) {
              cache.put(req, res.clone()).then(() => trimTileCache(cache)).catch(() => {});
            }
            return res;
          });
        })
      ).catch(() => fetch(req))
    );
    return;
  }

  // ── Servicios externos → directo a la red, sin guardar nada ───────
  if (!_isAppAsset(url)) return;

  // ── Archivos de la app → NETWORK-FIRST con tiempo límite ──────────
  // Con buena señal: siempre la versión más nueva (y se actualiza el caché).
  // Con señal débil: si hay copia guardada, a los pocos segundos se usa esa
  // (la descarga sigue y deja la copia al día para la próxima vez).
  // Sin señal: copia guardada.
  event.respondWith((async () => {
    const network = fetch(req).then((res) => {
      if (res && res.status === 200) {
        const copy = res.clone();
        event.waitUntil(caches.open(CACHE_NAME).then((c) => c.put(req, copy)).catch(() => {}));
      }
      return res;
    });
    network.catch(() => {});
    const cached = await caches.match(req);
    if (cached) {
      const timeout = new Promise((r) => setTimeout(() => r(null), NET_WAIT_MS));
      const res = await Promise.race([network.catch(() => null), timeout]);
      return res || cached;
    }
    try {
      return await network;
    } catch (e) {
      if (req.mode === 'navigate') {
        const shell = await caches.match('./index.html') || await caches.match('./');
        return shell || new Response('<h1>Offline - Truck Precision</h1>', {
          status: 503, headers: { 'Content-Type': 'text/html' }
        });
      }
      throw e;
    }
  })());
});

let _tileTrimCounter = 0;
async function trimTileCache(cache) {
  if (++_tileTrimCounter % 20 !== 0) return;
  try {
    const keys = await cache.keys();
    if (keys.length <= TILE_MAX_ENTRIES) return;
    const excess = keys.length - TILE_MAX_ENTRIES;
    await Promise.all(keys.slice(0, excess).map((k) => cache.delete(k)));
  } catch (e) {}
}

self.addEventListener('sync', (event) => {
  if (event.tag === 'gps-sync') {
    event.waitUntil(syncGPSData());
  }
});

async function syncGPSData() {
  const clients = await self.clients.matchAll();
  clients.forEach((client) => client.postMessage({ type: 'SYNC_GPS' }));
}
