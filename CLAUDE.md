# CLAUDE.md — Props NHL

Site d'analyse NHL en français (matchs en direct, props joueurs but/passe/point). Site statique publié par GitHub Pages, données rafraîchies par GitHub Actions, direct via un relais Cloudflare Worker gratuit. Aucun serveur à nous, aucune base de données : tout tient dans des fichiers JSON commités dans le dépôt.

## Règles du projet
- Ne rien casser : le modèle de probabilités, la mise à jour automatique et le suivi des pronos sont prioritaires.
- Gratuit uniquement : GitHub Pages + GitHub Actions + Cloudflare Workers (plan gratuit). Pas de base de données ni de service payant.
- Jamais de clé d'API dans le code ni dans `docs/`. La clé de cotes vit dans le secret GitHub `ODDS_API_KEY` et n'est lue que par `scripts/update.py` dans l'Action. Aucun appel à The Odds API depuis le navigateur.
- Budget The Odds API : 500 crédits/mois. Coût d'un appel `events/{id}/odds` = nombre de marchés × nombre de régions. `/events` est gratuit. Chaque marché ajouté multiplie la conso : vérifier le budget avant.
- Le modèle existe en DEUX copies qui doivent rester identiques : `modele()` dans `scripts/update.py` et `model()` dans `docs/props.html`. Toute modification doit être faite dans les deux.
- Une étape à la fois, commits clairs, tester avant de commiter, attendre l'accord de Milane entre les étapes. Expliquer en français simple (débutant).

## Structure
```
.github/workflows/update.yml   Action planifiée (toutes les heures, 20 passages/jour) + bouton manuel
.github/workflows/backtest.yml Recalcul du modèle sur la saison : chaque lundi 10h23 UTC + bouton manuel, même file (concurrency update) que le robot, écrit seulement docs/backtest.json
scripts/backtest.py            Recalcul (Lot 5d) : relit les feuilles de match de la saison, stats connues AVANT chaque jour, modele()/moyennes() importées de update.py (aucune copie) ; contrôle contre les probas figées des archives (2026-12-22 : 573 joueurs, écart max 0,02 pt)
scripts/update.py              Collecte API NHL + cotes, calcule le modèle, note et règle les pronos
docs/index.html                Accueil « Matchs » : hier / aujourd'hui / demain, direct via le relais, secours = data.json
docs/match.html                Fiche match (?id=…&vue=resume|props|stats|compos) en 4 onglets (.onglets #vues, gardés dans l'adresse et pendant le rafraîchissement 30 s ; par défaut Props avant le match, Résumé ensuite) : Résumé = score par période, 3 étoiles, tirs au but, choix de période + fil, « Saison des deux équipes » (Lot 5c : points, rang, bilans, rég./prol./t.a.b., bilan sur ce terrain, buts/match, 10 derniers + forme, série, meilleure valeur en gras, face-à-face de la saison via club-schedule-season de l'équipe à l'extérieur) ; Props = probas figées vs réel + stats du joueur (tirs cadrés, non cadrés recomptés dans play-by-play — tirs bloqués non comptés —, temps de glace), marché But : meilleure cote US, proba du marché et badge valeur (écart ≥ 5 pts, comme coteBk() de props.html ; odds de data.json ou de l'archive), Passe/Point : cote juste du modèle seulement ; Stats = choix de période (le même st.per filtre aussi le fil), carte des tirs, comparaison, gardiens, graphique des tirs cumulés (dessiné à l'ouverture de l'onglet, match entier seulement) ; Compos = compositions / effectifs avec absents probables ; secours = data.json (+ archives/), sans face-à-face ni stats détaillées
docs/classements.html         Classements : division, conférence, wild card, ligue + forme sur 10 matchs (direct standings/now, secours = data.json)
docs/leaders.html              Leaders : top 20 buts, passes, points, victoires, % arrêts, moyenne (data.json → ligue.leaders)
docs/equipe.html               Fiche équipe (?eq=TOR&vue=resume|calendrier|joueurs|ff) : bilan dom./ext./5/10 derniers, victoires et défaites rég./prol./t.a.b., séries, graphiques buts et points, calendrier, stats joueurs triables, face-à-face (saison en cours) ; direct standings + club-schedule-season + club-stats + roster ; secours = teams du robot (résumé seulement). Liens depuis classements, leaders et la fiche match
docs/joueur.html               Fiche joueur (?id=8478402) : saison (KPI), 10 derniers matchs (tableau + graphique buts/passes ou % arrêts), saison par saison + carrière, probas `pre` du robot si son équipe joue aujourd'hui/demain (+ cote US et badge valeur pour le but), profil buts/passes/points (Lot 6a : % de matchs avec but, passe, point, 2 pts et +, 3 tirs et +, moyennes par match, saison / 10 / 5 derniers, depuis game-log), modèle et réel match après match (Lots 5b-6a : onglets But/Passe/Point, archives/ + matchs terminés de data.json, cote US et marché pour le but seulement, tendance de la cote, bilan annoncé vs réel), tous ses matchs de la saison (tableau triable, graphiques repliés dans <details>), historique de ses pronos (late et absent hors bilan) ; direct player/{id}/landing + game-log/now ; secours = cs du robot. Liens depuis leaders, fiche équipe, fiche match (modèle, compositions)
docs/fiabilite.html            Fiabilité du modèle (?m=g|a|p) : réussite annoncée vs réelle + fourchette à 95 % (Wilson), par marché, score de Brier vs proba fixe, calibration par tranches de 10 pts, ROI but (cotes US) + ROI cumulé par jour ; uniquement picks.json (late et absent exclus, même calcul de ROI que Props) ; bandeau --warn sous 200 pronos réglés ; partie séparée « Recalcul sur toute la saison » (Lot 5d, docs/backtest.json : par marché, au seuil des pronos, par tranche, calibration repliée)
docs/installer.html            Installer l'appli : étapes iPhone (Safari → Partager → Sur l'écran d'accueil), Android (Chrome ⋮), ordinateur ; bouton direct si le navigateur propose beforeinstallprompt ; lien dans le pied de chaque page
docs/manifest.json             Application installable (nom, couleurs de la charte en hexa : seul endroit autorisé avec les images, le JSON n'étant pas lu par verif_charte)
docs/sw.js                     Service worker : réseau d'abord avec copie de secours (pages, JS, CSS, data/picks/transactions.json, délai 5 s), copie d'abord pour polices/icônes/Chart.js ; autres origines non touchées. Changer VERSION pour vider les copies
docs/img/                      Icônes (icone.svg favicon, 192, 512, maskable 512, apple-touch-icon 180) : rondelle sur fond bleu nuit, ligne de but rouge
docs/fonts/                    Barlow Condensed 600/700 + Inter variable (400-600), sous-ensembles latin et latin-ext, licence OFL (fonts/OFL.txt) ; @font-face en tête de theme.css
docs/props.html                Page Props (HTML + mise en page + JS, copie du modèle model()) ; ex-index.html
docs/js/config.js              PROXY = adresse du relais Cloudflare (vide = pas installé → données du robot)
docs/js/api.js                 nhl(chemin) via le relais (8 s max), robot() = data.json, jourNHL(), heureParis()
docs/charte.html               Page cachée de référence : chaque couleur et composant, dans les deux thèmes
docs/css/theme.css             SEUL fichier des couleurs (variables) + composants partagés
docs/js/theme.js               Thème auto/clair/sombre, couleur('--x') pour Chart.js, classeProba()
docs/js/equipes.js             SEUL fichier des couleurs d'équipes (32) + couleursMatch(), pastilleEquipe()
docs/js/composants.js          cle() (clé de nom des cotes, même règle que cle() de update.py, utilisée par props, joueur et match), rendreTriable(), graphique() (Chart.js redessiné au changement de thème), bandeau(), barre de navigation (<nav id="nav" data-page="…">, 5 onglets : Matchs, Classements, Leaders, Props, Fiabilité)
worker/worker.js               Relais Cloudflare : GET seulement, /v1/… de api-web.nhle.com, cache 20 s, CORS limité à milane54.github.io
worker/GUIDE.md                Déploiement pas à pas depuis le site de Cloudflare
tests/                         test_update.py (robot hors-ligne, sur fixtures/data.json + picks.json figés), test_worker.mjs (relais), serveur_test.py (faux relais), fixtures/v1 (réponses réelles de l'API), fixtures/live/v1 (matchs réels en cours, servis avec --reel)
docs/js/vendor/chart.umd.min.js  Chart.js 4.6.3 hébergé dans le dépôt (MIT)
scripts/verif_charte.py        Vérifie contrastes (≥ 4,5:1) et absence de couleur en dur
docs/data.json                 Données du jour (généré, ne pas éditer à la main)
docs/archives/AAAA-MM.json     Archive des matchs terminés depuis le 22/12/2026 (généré par le robot, ne pas éditer à la main) : lue par la fiche match quand le match n'est plus dans data.json
docs/transactions.json         Mouvements d'effectif détectés (généré par le robot, ne pas éditer à la main)
docs/picks.json                Historique des pronos (généré, ne pas éditer à la main)
docs/.nojekyll                 Désactive Jekyll sur Pages
```

## Flux des données
1. `update.yml` tourne toutes les heures à :17 de 12h à 7h UTC (13h17 → 8h17 à Paris en hiver), ou à la main via « Run workflow ». Durée max 10 min. Avant d'envoyer, `git pull --rebase` sur la branche courante (3 essais). Dépôt public : minutes Actions gratuites. GitHub peut décaler ou sauter un passage planifié.
2. `update.py` appelle l'API publique NHL `https://api-web.nhle.com/v1` :
   - `/standings/now` → `teams` (bilan, buts pour/contre, 10 derniers)
   - `/schedule/{date}` → `days` (jour NHL courant + suivant, date de New York)
   - `/club-stats/{équipe}/now` → `cs` (patineurs ≥ 5 matchs, gardiens)
   - `/gamecenter/{id}/boxscore` → règlement des pronos terminés
   - `/club-schedule-season/{équipe}/now` + boxscore du match précédent → `der` (filtre des absents, 1 fois par jour)
   - `/club-schedule-season/{équipe}/now` × 32 + `/skater-stats-leaders` + `/goalie-stats-leaders` → `ligue` (1 fois par jour, arrêt après 3 échecs)
   - `/roster/{équipe}/current` × 32 → `docs/transactions.json` (1 fois par jour, arrêt après 3 échecs ; jour noté fait si ≥ 30 équipes lues, sinon nouvel essai au passage suivant)
3. Cotes : The Odds API, marché `player_goal_scorer_anytime`, région `us`, 1 appel par match du jour, une seule fois par match (cache dans `data.json` → `odds`).
   Garde-fous (constantes en tête de `cotes()`) : seulement les matchs pas commencés qui débutent dans moins de 6 h (`FENETRE_COTES`), au plus 2 appels payants par match si les cotes ne sont pas encore publiées (`ESSAIS_MAX`, compteur `oddsTry`), aucun appel sous 15 crédits restants (`RESERVE_CREDITS`). `/events` n'est appelé que s'il reste un match à chercher.
   Conso estimée : ≈ 220 crédits/mois (≈ 7 matchs/jour × 1), pire cas ≈ 460 (2 essais pour chaque match). Clé de correspondance des noms : `cle()` (« C. McDavid » → « c mcdavid »), dans update.py et, pour le navigateur, une seule copie dans composants.js (toute modification dans les deux).
4. L'Action commite `docs/data.json`, `docs/picks.json`, `docs/transactions.json` et `docs/archives/` (« Données NHL AAAA-MM-JJ ») ; Pages republie `docs/`.

## Formats
`data.json` : `{odds, updated, standingsDate, days, veille, teams, cs, pre, res, credits, oddsTry, der, ligue}`
- `days[].games[]` = `{id, t, a, h, st, sa?, sh?}` : `st` état NHL (FUT/PRE à venir, LIVE/CRIT en cours, OFF/FINAL terminé), `sa`/`sh` score extérieur/domicile
- `veille` = `{date, games}` : matchs du jour NHL précédent (même format que `days[].games[]`, via `/score/{date}`), pour la page Matchs en mode secours. Les `pre`, `res`, `odds` d'hier sont gardés un jour de plus.
- `pre[gameId][playerId]` = `[P(but), P(passe), P(point)]` figées avant le début du match (plus recalculées ensuite)
- `res[gameId]` = `{s: [score ext, score dom], pl: {playerId: [buts, passes]}, n?: {playerId: [nom, équipe]}}` pour les matchs terminés (`n` depuis le Lot 5a, lu dans la feuille de match)
- `credits` = `{left, used, at}` lus dans les en-têtes de The Odds API
- `oddsTry[gameId]` = nombre d'appels payants déjà faits pour ce match (max 2)
- `der[EQ]` = `{jour, id, date, pl}` : dernier match terminé de l'équipe avant aujourd'hui et joueurs alignés (`pl`, playerIds), pour les équipes qui jouent aujourd'hui. Calculé une fois par jour (`/club-schedule-season/{EQ}/now` + boxscore, gratuits), relu ensuite.
- `teams[EQ]` = `{n, gp, gf, ga, w, l, ot, l10}` + depuis le Lot 3a `{div, conf, dseq, cseq, lseq, wc, pts, pp, rw, row, sow, sk, dom, ext}` (rangs, wild card, points, % pts, victoires réglementaires / +prol. / tirs au but, série « W3 », bilans domicile / extérieur « V-D-DP »)
- `ligue` = `{jour, forme, leaders}`, calculé une fois par jour : `forme[EQ]` = 10 derniers résultats de saison régulière, du plus ancien au plus récent (`V`, `D`, `P` = défaite prol./t.a.b. ; vérifié = bilan l10 officiel pour les 32 équipes le 21/12/2026) ; `leaders[cat]` = `[[playerId, nom, équipe, valeur, poste], …]` top 20, cat ∈ goals, assists, points, wins, savePctg, goalsAgainstAverage. Le relais ignore les paramètres d'adresse : les leaders (top 20 = `?categories=…&limit=20`) ne sont lus que par le robot.
- `cs[EQ].sk` = `[nom, poste, matchs, buts, passes, points, tirs, temps_glace_s, buts_PP, playerId]`
- `cs[EQ].go` = `[nom, titularisations, %arrêts]`
- `odds[gameId][cle_nom]` = `[meilleure_cote, proba_implicite_moyenne, nb_bookmakers]`

`archives/AAAA-MM.json` (Lot 5a, mois du jour NHL) = `{gameId: {d, t, a, h, s, pre, odds, pl, n}}` : jour NHL, heure de début, équipes, score, probas figées, cotes relevées, buts/passes et noms des joueurs. Écrit par `archiver()` à chaque passage pour les matchs terminés de data.json (aucun appel en plus), jamais effacé. Fiche match : si le match n'est pas dans data.json, `depuisArchive()` lit le mois (date du direct, sinon mois du robot et les 2 précédents). Environ 2,5 Ko par match, ≈ 3 Mo par saison.

`backtest.json` (Lot 5d) = `{genere, du, au, matchs, controle: {joueurs, ecart_max, part_05}, m: {g|a|p: 100 tranches de 1 pt × [n, somme_p, réussis, somme (p-réel)²]}}`. Joueurs qui ont joué seulement (pas d'absents), aucune cote (pas de ROI). Jamais mélangé aux vrais pronos.

`transactions.json` = `{jour, debut, effectifs, mouvements}` : `effectifs[EQ][playerId]` = `[nom, poste, numéro]` (relevé du jour) ; `mouvements` = `[{d, pid, nom, pos, de, vers, type}]`, 60 derniers jours, `type` ∈ `transfert` (quitte `de`, apparaît chez `vers` le même jour), `arrivee`, `depart`. DÉTECTION automatique (effectif d'un jour à l'autre), jamais présentée comme officielle. Premier relevé = point de départ sans mouvement. Équipe illisible ou < 15 joueurs → ancien relevé gardé ; > 8 changements en un jour dans une équipe → ignorés (réponse douteuse). Affiché dans la fiche équipe (Résumé) et la fiche joueur (`sectionMouvements()` de composants.js). Blessures : aucune source officielle gratuite → rien n'est affiché.

`picks.json` : liste de `{id, date, game, pid, player, team, opp, m, p, odds, mkt, res, ts?, late?}`
- On n'efface ni ne renomme jamais un champ ; on peut en ajouter.
- Pronos notés UNIQUEMENT pour les matchs pas encore commencés (`pas_commence()`). `ts` = heure d'enregistrement (UTC).
- `late: true` = noté après le début du match : exclu de tous les bilans. Les 11 du 20/12/2026 ont été posés à la main ; depuis le Lot 1 bis, le robot l'écrit lui-même (filet de sécurité) quand `ts` ≥ heure de début du match, uniquement pour les pronos qui ont un `ts`, et ne retire jamais un `late`.
- `m` : `g` but, `a` passe, `p` point ; `p` = proba du modèle (cote juste = 1/p)
- `odds` = meilleure cote US (un seul bookmaker) ; `mkt` = proba implicite moyenne US (cote moyenne = 1/mkt). But uniquement.
- `res` : `null` en attente, `1` réussi, `0` raté, `"absent"` n'a pas joué (exclu du bilan)
- Seuils d'enregistrement : `SEUILS` dans `update.py` (but 30 %, passe 35 %, point 55 %), joueurs ≥ 10 min de glace.
- Filtre des absents (Lot 2c) : pas de nouveau prono pour un joueur absent de la feuille du dernier match de son équipe (`der`). Les probas `pre` restent calculées et affichées. Panne de l'API → pas de filtre. Un prono déjà enregistré n'est jamais retiré. Le 20/12/2026, 15 pronos sur 144 réglés étaient « absent ».

## Commandes
```bash
python3 scripts/update.py          # exécution locale (réseau vers api-web.nhle.com requis ; sans ODDS_API_KEY, garde les cotes existantes)
python3 -m py_compile scripts/update.py
python3 tests/test_update.py         # robot hors-ligne (fausse API NHL et fausse Odds API) sur une copie de docs/
node tests/test_worker.mjs           # relais Cloudflare (méthodes, adresses, origine, cache)
python3 tests/serveur_test.py 8766 --direct   # faux relais ; ouvrir http://localhost:8000/index.html?proxy=http://localhost:8766 (--panne pour le mode secours, --reel pour des matchs réels en cours ; fiche : match.html?id=2026020578&proxy=…)
python3 scripts/verif_charte.py      # contrastes + aucune couleur en dur hors theme.css / equipes.js
python3 -m http.server -d docs 8000   # voir le site en local sur http://localhost:8000
```
Pas de dépendance externe : Python 3.12 standard uniquement.

## Direct (relais Cloudflare)
- L'API NHL n'envoie pas d'en-tête CORS (testé le 20/12/2026) : le navigateur passe par `worker/worker.js` déployé sur Cloudflare (`PROXY` dans `docs/js/config.js`).
- API publique mais non officielle et non documentée : toujours prévoir le secours (données du robot + bandeau), jamais de page vide ni d'erreur brute.
- Rafraîchissement 30 s seulement si un match est en cours, que le relais est configuré et que la page est visible.
- `?proxy=…` dans l'adresse n'est accepté qu'en local (localhost), pour les tests.
- Fiche match, absents : aucune source gratuite et officielle des blessés. Avant le match : effectif `/roster/{EQ}/current` + feuille du match précédent (`/club-schedule-season/{EQ}/now` → `/gamecenter/{id}/boxscore`) → ⚠️ « absent du dernier match » ; joueurs écartés (`right-rail` → `gameInfo.scratches`, vide le matin, rempli plus tard : heure exacte non vérifiée). Composition officielle = feuille de match, dès le coup d'envoi. Rafraîchissement 30 s dès 1 h 30 avant le début.
- Stats par période recomptées depuis `play-by-play` (vérifié le 21/12/2026 : identiques aux chiffres officiels du match entier, tirs cadrés à ±1 ; tirs bloqués NON fiables → seulement sur le match entier).

## Publication
GitHub Pages, source = branche par défaut, dossier `/docs`. Le bot pousse aussi sur cette branche : faire `git pull --rebase` avant de pousser.

## Charte graphique
Identité « patinoire » : fond bleu glace (clair) / bleu nuit (sombre), rouge de la ligne de but pour ce qui compte (buts, direct), bleu de la ligne bleue pour les actions.

Règles :
- TOUTES les couleurs sont des variables de `docs/css/theme.css` (`light-dark(clair, sombre)`, `color-scheme: light dark`, classes `.theme-clair` / `.theme-sombre` sur `<html>` pour forcer). Seule exception : couleurs d'équipes dans `docs/js/equipes.js`. Aucune couleur en dur ailleurs (HTML, JS, options Chart.js) : le JS lit les couleurs avec `couleur('--nom')`. Vérifier avec `scripts/verif_charte.py`.
- Base : `--bg`, `--card`, `--card-2`, `--ink`, `--mute`, `--line`, `--blue` (liens, boutons, onglet actif), `--red` (buts, marque), `--on-accent` (texte sur fond coloré).
- Sens (jamais décoratif) : `--live` direct · `--good` réussi/positif/victoire · `--bad` raté/ROI<0/défaite (orange : le rouge est réservé aux buts et au direct) · `--warn` avertissement (échantillon < 200, donnée manquante) · `--neutral` en attente/absent/à venir · `--model` tout ce qui vient du modèle · `--market` tout ce qui vient des bookmakers.
- Toujours un texte ou une icône en plus de la couleur (✓ réussi, ✗ raté, ⏳ en attente, « absent »).
- Contraste ≥ 4,5:1 sur `--card` pour toute couleur de texte, dans les deux thèmes.
- Échelle des probas (identique but/passe/point), fond léger + chiffre en `--ink` : < 15 % neutral, 15-30 % blue, 30-50 % model, ≥ 50 % good → `classeProba(p)` donne `p0`…`p3`.
- Valeur : écart = P(modèle) − proba implicite moyenne du marché. ≥ +5 pts : badge `valeur` ; ≤ −5 pts : texte `--mute`. (Les KPI « ROI valeur » du bilan gardent leur propre critère : proba × cote > 1,05.)
- Couleurs d'équipes : en petit seulement (liseré 3 px, pastille, courbes). Couleurs trop proches dans un match → secondaire de l'équipe à l'extérieur ; sur un fond où elle ne se voit pas, `couleursMatch(a, h, fond)` prend la secondaire ou éclaircit/fonce.
- Graphiques : série 1 blue, série 2 red, modèle model, marché market, réel ink ; grilles line, textes mute ; calibration diagonale pointillée neutral + points model ; ROI : ligne 0 en line, courbe good au-dessus / bad en dessous. Créer avec `graphique(canvas, () => config)` pour être redessiné au changement de thème.
- Typo : Barlow Condensed 600-700 (titres, scores, chiffres clés), Inter (texte ≥ 15 px mobile, 14 px tableaux denses), `tabular-nums`.
- Formes : grille 4 px, rayons 12 (cartes) / 8 (boutons) / 999 (pastilles), ombres légères en clair et aucune en sombre, zones tactiles ≥ 44 px, animations 150-200 ms coupées par `prefers-reduced-motion`.
- Zone `.inverse` : thème opposé à la page (bandeau de titre, panneau d'analyse).
- Composants (theme.css) : `.carte`, `.carte-match`, `.etat` (a-venir / direct / termine), `.badge` (valeur, reussi, rate, attente, absent, alerte, modele, marche), `.proba`, `.tableau`, `.onglets`, `.puces`, `.bandeau` (info / alerte / erreur), `.squelette`, `.kpi`, `.nav-principale` (bas sur mobile, haut sur ordinateur ; à installer au Lot 2), `.pied` (« 18+ »), `.bouton-theme`, `.forme` (pastilles V/D/P, via `pastillesForme('VDP…')` de composants.js).
- Polices hébergées dans `docs/fonts` (Lot 4c) : plus aucune requête vers Google. Couleur de la barre du téléphone (`meta theme-color`) posée par theme.js depuis `--bg` du bandeau `.inverse`.
- Favoris (Lot 4d) : `favoris` (composants.js) dans le localStorage de l'appareil, clé `favoris` = `{eq: ['TOR'], j: {playerId: nom}}`, sans compte ni serveur. Bouton `boutonFavori('eq'|'j', id, nom)` (`.bouton-fav`, ☆ Suivre / ★ suivi) sur la fiche équipe et la fiche joueur ; évènement `favoris` envoyé à chaque changement. Matchs : équipes suivies en premier + badge « ★ suivie » + bandeau « Mes favoris » ; Props : case « ★ Mes favoris » (joueur suivi ou son équipe) et ★ devant le nom.
- Hors connexion : bandeau `#hors-ligne` ajouté par composants.js en haut de `main` ; les pages retombent sur les données du robot gardées par le service worker.
