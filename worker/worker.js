/* Proxy Cloudflare Worker (gratuit) pour l'API publique NHL.
   Pourquoi : api-web.nhle.com n'envoie pas d'en-tête CORS, donc un navigateur ne peut pas lire ses réponses
   depuis milane54.github.io. Ce relais les récupère et les renvoie avec l'autorisation pour ce site seulement.

   Règles :
   - lecture seule : uniquement GET (et OPTIONS, la question préalable des navigateurs) ;
   - uniquement des adresses https://api-web.nhle.com/v1/… (pas d'autre site, pas de paramètres) ;
   - cache de 20 secondes : plusieurs visiteurs pendant un match = un seul appel à la NHL ;
   - autorisation CORS limitée à https://milane54.github.io ; une autre origine est refusée.
   Aucune clé, aucun secret : rien à configurer à part coller ce fichier. */

const ORIGINE = 'https://milane54.github.io';   // seul site autorisé à lire les réponses
const AMONT = 'https://api-web.nhle.com';       // seule API relayée
const CACHE_S = 20;                             // durée du cache en secondes
const CHEMIN = /^\/v1\/[A-Za-z0-9_\-\/.]{1,200}$/; // ex. /v1/score/2026-12-20, /v1/gamecenter/2026020577/landing

function entetes(extra = {}) {
  return { 'Access-Control-Allow-Origin': ORIGINE, 'Vary': 'Origin', ...extra };
}
function erreur(statut, message) {
  return new Response(JSON.stringify({ erreur: message }), {
    status: statut, headers: entetes({ 'Content-Type': 'application/json; charset=utf-8', 'Cache-Control': 'no-store' }),
  });
}

export default {
  async fetch(req, env, ctx) {
    const url = new URL(req.url);
    const origine = req.headers.get('Origin');
    // Un autre site (navigateur) qui essaie d'utiliser le relais : refusé
    if (origine && origine !== ORIGINE) return erreur(403, 'origine non autorisée');

    if (req.method === 'OPTIONS') {
      return new Response(null, { status: 204, headers: entetes({ 'Access-Control-Allow-Methods': 'GET', 'Access-Control-Max-Age': '86400' }) });
    }
    if (req.method !== 'GET') return erreur(405, 'lecture seule : GET uniquement');
    if (!CHEMIN.test(url.pathname) || url.pathname.includes('..')) return erreur(404, 'adresse non relayée');

    const cible = AMONT + url.pathname;          // les paramètres (?…) sont ignorés
    const cle = new Request(cible);              // clé du cache
    const cache = caches.default;
    let rep = await cache.match(cle);
    if (!rep) {
      let amont;
      try {
        amont = await fetch(cible, { headers: { 'User-Agent': 'nhl-props-proxy', 'Accept': 'application/json' }, redirect: 'follow' });
      } catch (e) {
        return erreur(502, 'API NHL injoignable');
      }
      if (!amont.ok) return erreur(amont.status === 404 ? 404 : 502, `API NHL : statut ${amont.status}`);
      rep = new Response(await amont.arrayBuffer(), {
        status: 200,
        headers: { 'Content-Type': 'application/json; charset=utf-8', 'Cache-Control': `public, max-age=${CACHE_S}` },
      });
      ctx.waitUntil(cache.put(cle, rep.clone()));
    }
    // Réponse (du cache ou fraîche) + autorisation CORS pour le site
    const h = new Headers(rep.headers);
    for (const [k, v] of Object.entries(entetes())) h.set(k, v);
    return new Response(rep.body, { status: 200, headers: h });
  },
};
