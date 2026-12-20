// Test du proxy (worker/worker.js) sans Cloudflare : on simule le cache et l'API NHL.
// Lancer : node tests/test_worker.mjs
import assert from 'node:assert/strict';
const appels = [];
globalThis.fetch = async (url) => { appels.push(url); return url.includes('introuvable') ? new Response('x', { status: 404 }) : new Response('{"ok":1}', { status: 200 }); };
const stock = new Map();
globalThis.caches = { default: { match: async r => stock.get(r.url)?.clone(), put: async (r, rep) => { stock.set(r.url, rep); } } };
const { default: w } = await import('../worker/worker.js');
const ctx = { waitUntil: p => p };
const R = (chemin, init = {}) => w.fetch(new Request('https://proxy.test' + chemin, init), {}, ctx);
const site = { headers: { Origin: 'https://milane54.github.io' } };

let r = await R('/v1/score/2026-12-20', site);
assert.equal(r.status, 200); assert.equal(r.headers.get('access-control-allow-origin'), 'https://milane54.github.io');
assert.equal(await r.text(), '{"ok":1}'); assert.equal(appels.at(-1), 'https://api-web.nhle.com/v1/score/2026-12-20');
r = await R('/v1/score/2026-12-20', site);                        // 2e fois : servi par le cache
assert.equal(r.status, 200); assert.equal(appels.length, 1, 'le cache doit éviter un 2e appel');
r = await R('/v1/score/2026-12-20?x=1', site); assert.equal(appels.length, 1, 'paramètres ignorés');
assert.equal((await R('/v1/score/now', { method: 'POST', ...site })).status, 405);
assert.equal((await R('/v1/score/now', { method: 'DELETE', ...site })).status, 405);
assert.equal((await R('/v1/score/now', { method: 'OPTIONS', ...site })).status, 204);
assert.equal((await R('/v2/score/now', site)).status, 404);
assert.equal((await R('/v1/../secret', site)).status, 404);
assert.equal((await R('/https://evil.example/v1/x', site)).status, 404);
assert.equal((await R('/v1/score/now', { headers: { Origin: 'https://autre-site.example' } })).status, 403);
assert.equal((await R('/v1/introuvable/x', site)).status, 404);
assert.equal((await R('/v1/score/2026-12-21')).status, 200, 'sans Origin (barre d’adresse) : autorisé');
console.log('proxy : tous les tests passent ✓', appels);
