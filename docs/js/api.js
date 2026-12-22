/* Accès aux données.
   - nhl('score/2026-12-20') : API NHL en direct, via le relais Cloudflare (js/config.js), 8 s maximum.
     Lève une erreur si le relais n'est pas installé, en panne, ou si l'API NHL ne répond pas.
   - robot() : dernières données écrites par le robot (data.json), toujours disponibles.
   - jourNHL(décalage) : date du jour NHL (heure de New York), ex. jourNHL(-1) = hier.
   - heureParis(date ISO) : « 23:00 » ; jourParis(« 2026-12-20 ») : « dim. 20 déc. ». */
(() => {
  // En local seulement (tests sur l'ordinateur), on peut pointer vers un faux relais : ?proxy=http://localhost:8766
  const local = ['localhost', '127.0.0.1'].includes(location.hostname);
  const relais = (local && new URLSearchParams(location.search).get('proxy')) || PROXY;

  window.directDisponible = () => !!relais;

  window.nhl = async (chemin, delai = 8000) => {
    if (!relais) throw new Error('relais non installé');
    const stop = new AbortController(), minuteur = setTimeout(() => stop.abort(), delai);
    try {
      const r = await fetch(`${relais.replace(/\/$/, '')}/v1/${chemin}`, { signal: stop.signal, cache: 'no-store' });
      if (!r.ok) throw new Error(`statut ${r.status}`);
      return await r.json();
    } finally { clearTimeout(minuteur); }
  };

  let donneesRobot;
  window.robot = async () => donneesRobot ||= await fetch('data.json', { cache: 'no-cache' }).then(r => { if (!r.ok) throw new Error('data.json'); return r.json(); });

  window.jourNHL = (decalage = 0) => {
    const ny = new Date(Date.now() + decalage * 864e5).toLocaleDateString('en-CA', { timeZone: 'America/New_York' });
    return ny; // format AAAA-MM-JJ
  };
  window.heureParis = iso => new Date(iso).toLocaleTimeString('fr-FR', { timeZone: 'Europe/Paris', hour: '2-digit', minute: '2-digit' });
  // Heure de Paris avec le jour quand le match a lieu chez nous le lendemain du jour NHL (New York) :
  // « 01:00 » un mardi à New York → « mer. 01:00 » à Paris.
  window.quandParis = iso => {
    const d = new Date(iso), j = z => d.toLocaleDateString('en-CA', { timeZone: z });
    return j('Europe/Paris') === j('America/New_York') ? heureParis(iso)
      : d.toLocaleDateString('fr-FR', { timeZone: 'Europe/Paris', weekday: 'short' }) + ' ' + heureParis(iso);
  };
  window.jourParis = date => new Date(date + 'T12:00:00Z').toLocaleDateString('fr-FR', { weekday: 'short', day: 'numeric', month: 'short', timeZone: 'UTC' });
  window.maintenantParis = () => new Date().toLocaleTimeString('fr-FR', { timeZone: 'Europe/Paris' });
})();
