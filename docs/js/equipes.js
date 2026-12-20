/* Couleurs des 32 équipes NHL : [principale, secondaire], d'après les chartes officielles des clubs.
   Fichier UNIQUE des couleurs d'équipes (avec css/theme.css, seul endroit où une couleur est écrite).
   Usage limité par la charte : liseré de 3 px, pastille à côté du sigle, courbes de comparaison.
   Jamais en fond de grande surface, jamais pour du texte.
   À vérifier si une équipe change d'identité (Utah, devenu Mammoth en 2025 : confiance moyenne). */
const EQUIPES = {
  ANA: ['#fc4c02', '#b9975b'], BOS: ['#ffb81c', '#000000'], BUF: ['#003087', '#ffb81c'],
  CGY: ['#c8102e', '#f1be48'], CAR: ['#ce1126', '#a2aaad'], CHI: ['#cf0a2c', '#000000'],
  COL: ['#6f263d', '#236192'], CBJ: ['#002654', '#ce1126'], DAL: ['#006847', '#8f8f8c'],
  DET: ['#ce1126', '#ffffff'], EDM: ['#041e42', '#ff4c00'], FLA: ['#c8102e', '#041e42'],
  LAK: ['#111111', '#a2aaad'], MIN: ['#154734', '#a6192e'], MTL: ['#af1e2d', '#192168'],
  NSH: ['#ffb81c', '#041e42'], NJD: ['#ce1126', '#000000'], NYI: ['#00539b', '#f47d30'],
  NYR: ['#0038a8', '#ce1126'], OTT: ['#da1a32', '#b79257'], PHI: ['#f74902', '#000000'],
  PIT: ['#fcb514', '#000000'], SJS: ['#006d75', '#ea7200'], SEA: ['#001628', '#99d9d9'],
  STL: ['#002f87', '#fcb514'], TBL: ['#002868', '#ffffff'], TOR: ['#00205b', '#ffffff'],
  UTA: ['#010101', '#6cace4'], VAN: ['#00205b', '#00843d'], VGK: ['#b4975a', '#333f42'],
  WSH: ['#c8102e', '#041e42'], WPG: ['#041e42', '#004c97'],
};

(() => {
  const rgb = h => [1, 3, 5].map(i => parseInt(h.slice(i, i + 2), 16));
  // Distance perçue entre deux couleurs (formule « redmean », suffisante pour comparer deux maillots)
  function distance(a, b) {
    const [r1, g1, b1] = rgb(a), [r2, g2, b2] = rgb(b), rm = (r1 + r2) / 2;
    return Math.sqrt((2 + rm / 256) * (r1 - r2) ** 2 + 4 * (g1 - g2) ** 2 + (2 + (255 - rm) / 256) * (b1 - b2) ** 2);
  }
  const SEUIL = 150; // en dessous, deux couleurs se confondent à l'œil
  // Luminance relative (WCAG) d'une couleur « #rrggbb » ou « rgb(r, g, b) »
  const lum = c => {
    const v = c.startsWith('#') ? rgb(c) : c.match(/[\d.]+/g).slice(0, 3).map(Number);
    const [r, g, b] = v.map(x => { x /= 255; return x <= .03928 ? x / 12.92 : ((x + .055) / 1.055) ** 2.4; });
    return .2126 * r + .7152 * g + .0722 * b;
  };
  const contraste = (a, b) => { const [x, y] = [lum(a), lum(b)].sort((m, n) => n - m); return (x + .05) / (y + .05); };
  const LISIBLE = 1.6; // contraste minimal d'une courbe ou d'une pastille avec le fond
  // Éclaircit (fond sombre) ou fonce (fond clair) une couleur jusqu'à ce qu'elle se voie sur le fond
  const ajuster = (c, fond) => {
    const vers = lum(fond) < .2 ? 255 : 0, v = rgb(c);
    for (let t = 0; t <= 1; t += .1) {
      const m = '#' + v.map(x => Math.round(x + (vers - x) * t).toString(16).padStart(2, '0')).join('');
      if (contraste(m, fond) >= LISIBLE + .4) return m;
    }
    return c;
  };

  /** Couleur principale d'une équipe (gris neutre de la charte si sigle inconnu). */
  window.couleurEquipe = ab => EQUIPES[ab]?.[0] || 'var(--neutral)';

  /** Couleurs d'un match {a, h} : si les deux principales sont trop proches,
      l'équipe à l'extérieur prend sa secondaire (règle de la charte).
      fond (facultatif, ex. couleur('--card')) : pour les courbes de graphiques, une couleur
      invisible sur ce fond (marine sur fond nuit) est remplacée par la secondaire. */
  window.couleursMatch = (a, h, fond) => {
    const ca = EQUIPES[a], ch = EQUIPES[h];
    if (!ca || !ch) return { a: couleurEquipe(a), h: couleurEquipe(h) };
    const voit = c => !fond || contraste(c, fond) >= LISIBLE;
    // Domicile : sa principale, ou sa secondaire si la principale ne se voit pas sur le fond
    let coulH = voit(ch[0]) || !voit(ch[1]) ? ch[0] : ch[1];
    // Extérieur : la première de ses couleurs qui se voit ET se distingue de celle du domicile,
    // sinon la première qui se distingue (on l'éclaircira), sinon sa secondaire
    const distincte = c => distance(c, coulH) >= SEUIL;
    let coulA = [ca[0], ca[1]].find(c => voit(c) && distincte(c)) || [ca[0], ca[1]].find(distincte) || ca[1];
    if (fond) { coulA = voit(coulA) ? coulA : ajuster(coulA, fond); coulH = voit(coulH) ? coulH : ajuster(coulH, fond); }
    return { a: coulA, h: coulH };
  };

  /** Pastille de couleur à placer à côté d'un sigle (décorative : le sigle reste écrit). */
  window.pastilleEquipe = (ab, c) =>
    `<span class="pastille-eq" style="--eq:${c || couleurEquipe(ab)}" aria-hidden="true"></span>`;
})();
