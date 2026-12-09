/* Service worker « A voté ! » : le site reste utilisable sans réseau après une première visite.
   - Pages et données (positions mises à jour 2 fois par jour, export CSV compris) : réseau d'abord, copie locale seulement si le réseau ne répond pas.
   - Polices, images, styles : copie locale d'abord, rafraîchie en arrière-plan.
   - Vidéos et requêtes vers d'autres sites : jamais interceptées.
   Rien d'autre n'est stocké : aucune réponse au questionnaire ne passe par ici (elles restent dans le navigateur). */
const CACHE = "avote-v1";
const SHELL = ["./", "data.js", "fonts/fonts.css", "manifest.webmanifest", "icon-192.png"];

self.addEventListener("install", e => {
  e.waitUntil(caches.open(CACHE).then(c => c.addAll(SHELL)).then(() => self.skipWaiting()));
});

self.addEventListener("activate", e => {
  e.waitUntil(caches.keys()
    .then(keys => Promise.all(keys.filter(k => k !== CACHE).map(k => caches.delete(k))))
    .then(() => self.clients.claim()));
});

function networkFirst(req) {
  return fetch(req).then(res => {
    if (res.ok) { const copy = res.clone(); caches.open(CACHE).then(c => c.put(req, copy)); }
    return res;
  }).catch(() => caches.match(req, { ignoreSearch: true }).then(r => r || caches.match("./")));
}

function staleWhileRevalidate(req) {
  return caches.open(CACHE).then(c => c.match(req).then(hit => {
    const net = fetch(req).then(res => { if (res.ok) c.put(req, res.clone()); return res; }).catch(() => hit);
    return hit || net;
  }));
}

self.addEventListener("fetch", e => {
  const req = e.request;
  if (req.method !== "GET") return;
  const url = new URL(req.url);
  if (url.origin !== location.origin) return;
  if (/\.(webm|mp4)$/i.test(url.pathname) || req.headers.has("range")) return;
  if (req.mode === "navigate" || /\.(html|js|json|ics|xml|csv)$/i.test(url.pathname) || url.pathname.endsWith("/")) {
    e.respondWith(networkFirst(req));
  } else {
    e.respondWith(staleWhileRevalidate(req));
  }
});
