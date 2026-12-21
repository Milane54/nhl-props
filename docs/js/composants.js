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
})();
