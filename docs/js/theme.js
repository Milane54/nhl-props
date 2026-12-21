/* Thème clair / sombre et lecture des couleurs de la charte.
   - Par défaut le site suit le réglage du téléphone.
   - Le bouton (classe .bouton-theme) fait tourner : Auto → Clair → Sombre, mémorisé sur l'appareil.
   - couleur('--blue') renvoie la couleur réelle (rgb) du thème affiché, pour Chart.js.
   - surChangementTheme(fn) appelle fn quand le thème change (pour redessiner les graphiques).
   Ce script est chargé dans <head> pour appliquer le thème avant l'affichage (pas de flash). */
(() => {
  const CLE = 'theme';                       // clé de stockage sur l'appareil
  const MODES = ['auto', 'clair', 'sombre'];
  const NOMS = { auto: 'Thème auto', clair: 'Thème clair', sombre: 'Thème sombre' };
  const ICONES = { auto: '◐', clair: '☀', sombre: '☾' };
  const html = document.documentElement;
  const abonnes = [];

  const lire = () => { try { return localStorage.getItem(CLE) || 'auto'; } catch { return 'auto'; } };
  function appliquer(mode) {
    html.classList.toggle('theme-clair', mode === 'clair');
    html.classList.toggle('theme-sombre', mode === 'sombre');
    for (const b of document.querySelectorAll('.bouton-theme')) {
      b.textContent = `${ICONES[mode]} ${NOMS[mode]}`;
      b.setAttribute('aria-label', `${NOMS[mode]} (changer)`);
    }
    abonnes.forEach(fn => fn());
  }
  appliquer(lire());

  // Le téléphone passe en sombre ou en clair : on prévient les graphiques
  matchMedia('(prefers-color-scheme: dark)').addEventListener('change', () => abonnes.forEach(fn => fn()));

  document.addEventListener('click', e => {
    const b = e.target.closest('.bouton-theme');
    if (!b) return;
    const suivant = MODES[(MODES.indexOf(lire()) + 1) % MODES.length];
    try { localStorage.setItem(CLE, suivant); } catch {}
    appliquer(suivant);
  });
  document.addEventListener('DOMContentLoaded', () => appliquer(lire()));

  // Couleur réelle d'une variable : on la pose sur un élément témoin et on lit la couleur calculée.
  // (getPropertyValue rendrait le texte « light-dark(…) », inutilisable par Chart.js.)
  let temoin;
  window.couleur = (nom, dans = document.body) => {
    if (!temoin) { temoin = document.createElement('i'); temoin.hidden = true; }
    dans.appendChild(temoin);
    temoin.style.color = `var(${nom})`;
    const c = getComputedStyle(temoin).color;
    temoin.remove();
    return c;
  };
  // Même couleur avec une transparence (0 à 1), pour les fonds de graphiques
  window.couleurAlpha = (nom, a) => couleur(nom).replace(/rgba?\(([^)]+)\)/, (_, v) => {
    const [r, g, b] = v.split(/[ ,/]+/);
    return `rgba(${r}, ${g}, ${b}, ${a})`;
  });
  window.surChangementTheme = fn => abonnes.push(fn);

  // Couleur de la barre du téléphone (application installée) = fond du bandeau de titre, lue dans la charte
  function barre() {
    if (!document.body) return;
    let m = document.querySelector('meta[name="theme-color"]');
    if (!m) { m = document.createElement('meta'); m.name = 'theme-color'; document.head.appendChild(m); }
    m.content = couleur('--bg', document.querySelector('header.inverse') || document.body);
  }
  abonnes.push(barre);
  document.addEventListener('DOMContentLoaded', barre);

  // Échelle des probabilités (charte) : classe p0 à p3
  window.classeProba = p => p >= .5 ? 'p3' : p >= .3 ? 'p2' : p >= .15 ? 'p1' : 'p0';
})();
