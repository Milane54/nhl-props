/* Service worker de Props NHL : garde une copie des pages et des dernières données sur le téléphone.
   - Pages, scripts, styles et données (data.json, picks.json, transactions.json) : réseau d'abord (toujours la version
     à jour), copie gardée en secours si le réseau ne répond pas en 5 s ou est coupé.
   - Polices, icônes, Chart.js : copie d'abord (ils ne changent jamais).
   - Tout le reste (relais Cloudflare du direct, photos des joueurs) : pas touché, le site gère déjà la panne.
   Pour forcer le remplacement de toutes les copies : changer VERSION. */
const VERSION = 'props-nhl-v1';
const BASE = ['./', 'index.html', 'match.html', 'classements.html', 'leaders.html', 'equipe.html', 'joueur.html', 'props.html', 'fiabilite.html', 'installer.html',
  'css/theme.css', 'js/theme.js', 'js/equipes.js', 'js/composants.js', 'js/config.js', 'js/api.js', 'js/vendor/chart.umd.min.js', 'data.json', 'picks.json',
  'manifest.json', 'img/icone.svg', 'img/icone-192.png',
  'fonts/inter-latin.woff2', 'fonts/barlow-condensed-600-latin.woff2', 'fonts/barlow-condensed-700-latin.woff2'];
const FIXES = /\/(fonts|img)\/|\/vendor\//;

self.addEventListener('install', e => {
  // chaque fichier séparément : un fichier manquant n'empêche pas l'installation
  e.waitUntil(caches.open(VERSION).then(c => Promise.all(BASE.map(u => c.add(new Request(u, { cache: 'reload' })).catch(() => {})))).then(() => self.skipWaiting()));
});
self.addEventListener('activate', e => {
  e.waitUntil(caches.keys().then(k => Promise.all(k.filter(n => n !== VERSION).map(n => caches.delete(n)))).then(() => self.clients.claim()));
});

async function reseauDAbord(req) {
  const c = await caches.open(VERSION);
  try {
    const r = await Promise.race([fetch(req), new Promise((_, non) => setTimeout(() => non(new Error('lent')), 5000))]);
    if (r.ok) c.put(req, r.clone());
    return r;
  } catch (e) {
    const copie = await c.match(req, { ignoreSearch: true });
    if (copie) return copie;
    if (req.mode === 'navigate') return (await c.match('index.html')) || Response.error();
    throw e;
  }
}
async function copieDAbord(req) {
  const c = await caches.open(VERSION), copie = await c.match(req);
  if (copie) return copie;
  const r = await fetch(req);
  if (r.ok) c.put(req, r.clone());
  return r;
}
self.addEventListener('fetch', e => {
  const u = new URL(e.request.url);
  if (e.request.method !== 'GET' || u.origin !== location.origin) return;   // relais du direct, photos : le navigateur s'en charge
  e.respondWith(FIXES.test(u.pathname) ? copieDAbord(e.request) : reseauDAbord(e.request));
});
