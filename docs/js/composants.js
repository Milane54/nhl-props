/* Composants réutilisables (à charger après js/theme.js).
   - rendreTriable(table) : tri d'un tableau .tableau en cliquant sur les en-têtes.
   - graphique(canvas, fabrique) : graphique Chart.js aux couleurs de la charte, redessiné au changement de thème.
   - bandeau(type, texte) : HTML d'un bandeau d'info, d'alerte ou d'erreur.
   - <nav id="nav" data-page="props"></nav> : barre de navigation principale (remplie automatiquement). */
(() => {
  /* --- Forme : 'VDP…' → pastilles (V victoire, D défaite, P défaite en prolongation / tirs au but) --- */
  window.pastillesForme = f => f ? `<span class="forme" aria-label="Forme : ${f.length} derniers matchs, du plus ancien au plus récent">` +
    [...f].map(c => `<i class="${c === 'V' ? 'v' : c === 'D' ? 'd' : 'p'}" title="${c === 'V' ? 'Victoire' : c === 'D' ? 'Défaite' : 'Défaite en prolongation ou aux tirs au but'}">${c}</i>`).join('') + '</span>' : '';

  /* --- Tableau triable ---
     Chaque <th> devient un bouton. Valeur de tri d'une cellule : data-v si présent, sinon son texte. data-v="" (donnée manquante) reste toujours en bas.
     Nombres triés comme des nombres, le reste par ordre alphabétique français. */
  window.rendreTriable = table => {
    const ths = [...table.tHead.rows[0].cells];
    ths.forEach((th, i) => {
      th.innerHTML = `<button type="button">${th.innerHTML}</button>`;
      th.firstChild.addEventListener('click', () => {
        const desc = th.getAttribute('aria-sort') !== 'descending';
        ths.forEach(x => x.removeAttribute('aria-sort'));
        th.setAttribute('aria-sort', desc ? 'descending' : 'ascending');
        const val = tr => { const c = tr.cells[i]; return c?.dataset.v ?? c?.textContent.trim() ?? ''; };
        const rows = [...table.tBodies[0].rows].sort((x, y) => {
          const a = val(x), b = val(y), na = parseFloat(a), nb = parseFloat(b);
          if ((a === '') !== (b === '')) return a === '' ? 1 : -1;   // case vide (data-v="") : toujours en bas
          const r = !isNaN(na) && !isNaN(nb) ? na - nb : a.localeCompare(b, 'fr');
          return desc ? -r : r;
        });
        table.tBodies[0].append(...rows);
      });
    });
  };

  /* --- Graphiques Chart.js ---
     fabrique() renvoie la configuration Chart.js ; elle est rappelée à chaque changement de thème,
     et doit lire ses couleurs avec couleur('--…') (jamais de couleur écrite en dur). */
  function reglagesCharte() {
    if (!window.Chart) return;
    Chart.defaults.color = couleur('--mute');               // textes des axes et légendes
    Chart.defaults.borderColor = couleur('--line');         // grilles
    Chart.defaults.font.family = getComputedStyle(document.body).fontFamily;
    Chart.defaults.font.size = 13;
    Chart.defaults.plugins.tooltip.backgroundColor = couleur('--ink');
    Chart.defaults.plugins.tooltip.titleColor = couleur('--bg');
    Chart.defaults.plugins.tooltip.bodyColor = couleur('--bg');
    Chart.defaults.animation.duration = matchMedia('(prefers-reduced-motion: reduce)').matches ? 0 : 200;
  }
  const graphiques = [];
  window.graphique = (canvas, fabrique) => {
    // oublie les graphiques dont le canvas a été retiré de la page (page redessinée)
    for (let i = graphiques.length - 1; i >= 0; i--) if (!graphiques[i].canvas.isConnected) { graphiques[i].chart.destroy(); graphiques.splice(i, 1); }
    reglagesCharte();
    const g = { canvas, fabrique, chart: new Chart(canvas, fabrique()) };
    graphiques.push(g);
    return g;
  };
  surChangementTheme(() => {
    reglagesCharte();
    for (const g of graphiques) { if (!g.canvas.isConnected) continue; g.chart.destroy(); g.chart = new Chart(g.canvas, g.fabrique()); }
  });

  /* --- Bandeau --- */
  const echap = s => String(s).replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
  /* --- Mouvements d'effectif DÉTECTÉS par le robot (transactions.json) : comparaison de l'effectif NHL d'un jour à l'autre ---
     transactions() lit le fichier (null si absent) ; sectionMouvements(T, liste, eq) donne la section HTML (eq = équipe vue, sinon fiche joueur). */
  // Clé de nom des cotes, identique à cle() de scripts/update.py : « C. McDavid » ou « Connor McDavid » → « c mcdavid »
  window.cle = n => { const p = String(n || '').normalize('NFKD').replace(/[\u0300-\u036f]/g, '').toLowerCase().replace(/\./g, ' ').split(/\s+/).filter(Boolean); return p.length > 1 ? p[0][0] + ' ' + p.slice(1).join(' ') : p.join(''); };
  window.transactions = () => fetch('transactions.json', { cache: 'no-cache' }).then(r => r.ok ? r.json() : null).catch(() => null);
  window.sectionMouvements = (T, liste, eq) => {
    if (!T) return '';
    const jour = d => new Date(d + 'T12:00:00Z').toLocaleDateString('fr-FR', { timeZone: 'UTC', weekday: 'short', day: 'numeric', month: 'short' });
    const lien = ab => `<a href="equipe.html?eq=${encodeURIComponent(ab)}">${echap(ab)}</a>`;
    const quoi = m => m.type === 'transfert' ? (eq && m.vers === eq ? `<span class="badge">⇄ arrivé de ${lien(m.de)}</span>` : eq ? `<span class="badge">⇄ parti chez ${lien(m.vers)}</span>` : `<span class="badge">⇄ ${lien(m.de)} → ${lien(m.vers)}</span>`)
      : m.type === 'arrivee' ? `<span class="badge">＋ ajouté à l'effectif${eq ? '' : ' de ' + lien(m.vers)}</span>` : `<span class="badge">− retiré de l'effectif${eq ? '' : ' de ' + lien(m.de)}</span>`;
    const lignes = liste.slice(0, 20).map(m => `<li${eq ? '' : ' class="sans-nom"'}><span class="date">${jour(m.d)}</span>${eq ? `<span><a href="joueur.html?id=${encodeURIComponent(m.pid)}"><b>${echap(m.nom)}</b></a> <small>${echap(m.pos || '')}</small></span>` : ''}${quoi(m)}</li>`).join('');
    return `<section class="mouvements"><h2>Mouvements d'effectif détectés</h2>` +
      (liste.length ? `<ul>${lignes}</ul>` : `<p class="note">Aucun mouvement détecté depuis le début du suivi (${jour(T.debut || T.jour)}).</p>`) +
      `<p class="note">Détection automatique, pas une liste officielle : le robot compare chaque jour l'effectif NHL de chaque équipe avec celui de la veille. Un « retrait » peut être un envoi en ligue mineure, une longue blessure ou un échange. ` +
      `Blessures : aucune source officielle et gratuite connue, donc rien n'est affiché. Suivi depuis le ${jour(T.debut || T.jour)}, 60 derniers jours.</p></section>`;
  };

  window.bandeau = (type, texte) => `<div class="bandeau ${type || ''}" role="${type === 'erreur' ? 'alert' : 'status'}">${echap(texte)}</div>`;

  /* --- Navigation principale ---
     Seulement les pages qui existent (Classements, Fiabilité et Plus arriveront avec leurs lots). */
  const PAGES = [['index.html', 'matchs', 'Matchs', '🏒'], ['classements.html', 'classements', 'Classements', '📊'], ['leaders.html', 'leaders', 'Leaders', '🏆'], ['props.html', 'props', 'Props', '🎯'], ['fiabilite.html', 'fiabilite', 'Fiabilité', '📈']];
  document.addEventListener('DOMContentLoaded', () => {
    const nav = document.getElementById('nav');
    if (!nav) return;
    nav.className = 'nav-principale fixe';
    nav.setAttribute('aria-label', 'Navigation principale');
    nav.innerHTML = '<ul>' + PAGES.map(([url, id, nom, ic]) =>
      `<li><a href="${url}"${nav.dataset.page === id ? ' aria-current="page"' : ''}><span class="ic" aria-hidden="true">${ic}</span>${nom}</a></li>`).join('') + '</ul>';
  });

  /* --- Application installable : service worker (copie des pages et des données sur le téléphone, voir sw.js) --- */
  if ('serviceWorker' in navigator && (location.protocol === 'https:' || location.hostname === 'localhost'))
    addEventListener('load', () => navigator.serviceWorker.register('sw.js').catch(() => {}));
  // Hors connexion : bandeau en haut de page (les pages affichent alors les dernières données gardées)
  function horsLigne() {
    let b = document.getElementById('hors-ligne');
    if (navigator.onLine) { b?.remove(); return; }
    if (b || !document.querySelector('main')) return;
    b = document.createElement('div'); b.id = 'hors-ligne'; b.className = 'wrap'; b.style.paddingTop = '12px';
    b.innerHTML = bandeau('alerte', 'Hors connexion : tu vois les dernières données gardées sur ton téléphone. Elles se mettront à jour au retour du réseau.');
    document.querySelector('main').before(b);
  }
  addEventListener('online', horsLigne); addEventListener('offline', horsLigne);
  document.addEventListener('DOMContentLoaded', () => {
    horsLigne();
    // lien vers la page d'installation dans le pied de page
    const pied = document.querySelector('.pied');
    if (pied && !pied.querySelector('a[href="installer.html"]')) pied.insertAdjacentHTML('beforeend', ' · <a href="installer.html">📲 Installer l\'appli</a>');
  });

  /* --- Favoris : équipes et joueurs suivis, gardés UNIQUEMENT sur cet appareil (localStorage, pas de compte, pas de serveur) ---
     favoris.equipe(ab) / favoris.joueur(id) : suivi ou non ; favoris.lire() = {eq: ['TOR'], j: {'8478402': 'C. McDavid'}}
     boutonFavori('eq', 'TOR', 'Maple Leafs') ou boutonFavori('j', 8478402, 'C. McDavid') : bouton ☆ / ★ ;
     à chaque changement, l'évènement « favoris » est envoyé à la page (document) pour qu'elle se redessine. */
  const CLE_FAV = 'favoris';
  const lireFav = () => { try { const f = JSON.parse(localStorage.getItem(CLE_FAV)) || {}; return { eq: Array.isArray(f.eq) ? f.eq : [], j: f.j && typeof f.j === 'object' ? f.j : {} }; } catch { return { eq: [], j: {} }; } };
  window.favoris = {
    lire: lireFav,
    equipe: ab => lireFav().eq.includes(ab),
    joueur: id => String(id) in lireFav().j,
    basculer(type, id, nom) {
      const f = lireFav(); id = String(id);
      if (type === 'eq') f.eq = f.eq.includes(id) ? f.eq.filter(x => x !== id) : [...f.eq, id].sort();
      else if (id in f.j) delete f.j[id]; else f.j[id] = nom || id;
      try { localStorage.setItem(CLE_FAV, JSON.stringify(f)); } catch {}
      document.dispatchEvent(new CustomEvent('favoris'));
    },
  };
  const texteFav = (type, oui) => oui ? (type === 'eq' ? '★ Équipe suivie' : '★ Joueur suivi') : '☆ Suivre';
  window.boutonFavori = (type, id, nom) => {
    const oui = type === 'eq' ? favoris.equipe(String(id)) : favoris.joueur(id);
    return `<button type="button" class="bouton-fav" data-fav="${type}" data-id="${echap(String(id))}" data-nom="${echap(nom || '')}" aria-pressed="${oui}" aria-label="${oui ? 'Ne plus suivre' : 'Suivre'} ${echap(nom || String(id))}">${texteFav(type, oui)}</button>`;
  };
  document.addEventListener('click', e => {
    const b = e.target.closest('.bouton-fav'); if (!b) return;
    e.preventDefault();
    favoris.basculer(b.dataset.fav, b.dataset.id, b.dataset.nom);
    for (const x of document.querySelectorAll(`.bouton-fav[data-fav="${b.dataset.fav}"][data-id="${CSS.escape(b.dataset.id)}"]`)) {
      const oui = b.dataset.fav === 'eq' ? favoris.equipe(x.dataset.id) : favoris.joueur(x.dataset.id);
      x.setAttribute('aria-pressed', oui); x.textContent = texteFav(x.dataset.fav, oui);
      x.setAttribute('aria-label', `${oui ? 'Ne plus suivre' : 'Suivre'} ${x.dataset.nom || x.dataset.id}`);
    }
  });
})();
