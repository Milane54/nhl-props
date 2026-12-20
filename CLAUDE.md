# CLAUDE.md — Props NHL

Outil d'analyse des props joueurs NHL (but, passe, point). Site statique publié par GitHub Pages, données rafraîchies par GitHub Actions. Aucun serveur, aucune base de données : tout tient dans des fichiers JSON commités dans le dépôt.

## Règles du projet
- Ne rien casser : le modèle de probabilités, la mise à jour automatique et le suivi des pronos sont prioritaires.
- Gratuit uniquement : GitHub Pages + GitHub Actions. Pas de nouvelle base de données ni de service payant.
- Jamais de clé d'API dans le code ni dans `docs/`. La clé de cotes vit dans le secret GitHub `ODDS_API_KEY` et n'est lue que par `scripts/update.py` dans l'Action. Aucun appel à The Odds API depuis le navigateur.
- Budget The Odds API : 500 crédits/mois. Coût d'un appel `events/{id}/odds` = nombre de marchés × nombre de régions. `/events` est gratuit. Chaque marché ajouté multiplie la conso : vérifier le budget avant.
- Le modèle existe en DEUX copies qui doivent rester identiques : `modele()` dans `scripts/update.py` et `model()` dans `docs/index.html`. Toute modification doit être faite dans les deux.
- Une étape à la fois, commits clairs, tester avant de commiter, attendre l'accord de Milane entre les étapes. Expliquer en français simple (débutant).

## Structure
```
.github/workflows/update.yml   Action planifiée (toutes les heures, 20 passages/jour) + bouton manuel
scripts/update.py              Collecte API NHL + cotes, calcule le modèle, note et règle les pronos
docs/index.html                Tout le site (HTML + CSS + JS dans un seul fichier)
docs/data.json                 Données du jour (généré, ne pas éditer à la main)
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
3. Cotes : The Odds API, marché `player_goal_scorer_anytime`, région `us`, 1 appel par match du jour, une seule fois par match (cache dans `data.json` → `odds`).
   Garde-fous (constantes en tête de `cotes()`) : seulement les matchs pas commencés qui débutent dans moins de 6 h (`FENETRE_COTES`), au plus 2 appels payants par match si les cotes ne sont pas encore publiées (`ESSAIS_MAX`, compteur `oddsTry`), aucun appel sous 15 crédits restants (`RESERVE_CREDITS`). `/events` n'est appelé que s'il reste un match à chercher.
   Conso estimée : ≈ 220 crédits/mois (≈ 7 matchs/jour × 1), pire cas ≈ 460 (2 essais pour chaque match). Clé de correspondance des noms : `cle()` (« C. McDavid » → « c mcdavid »).
4. L'Action commite `docs/data.json` et `docs/picks.json` (« Données NHL AAAA-MM-JJ ») ; Pages republie `docs/`.

## Formats
`data.json` : `{odds, updated, standingsDate, days, teams, cs, pre, res, credits, oddsTry}`
- `days[].games[]` = `{id, t, a, h, st, sa?, sh?}` : `st` état NHL (FUT/PRE à venir, LIVE/CRIT en cours, OFF/FINAL terminé), `sa`/`sh` score extérieur/domicile
- `pre[gameId][playerId]` = `[P(but), P(passe), P(point)]` figées avant le début du match (plus recalculées ensuite)
- `res[gameId]` = `{s: [score ext, score dom], pl: {playerId: [buts, passes]}}` pour les matchs terminés
- `credits` = `{left, used, at}` lus dans les en-têtes de The Odds API
- `oddsTry[gameId]` = nombre d'appels payants déjà faits pour ce match (max 2)
- `cs[EQ].sk` = `[nom, poste, matchs, buts, passes, points, tirs, temps_glace_s, buts_PP, playerId]`
- `cs[EQ].go` = `[nom, titularisations, %arrêts]`
- `odds[gameId][cle_nom]` = `[meilleure_cote, proba_implicite_moyenne, nb_bookmakers]`

`picks.json` : liste de `{id, date, game, pid, player, team, opp, m, p, odds, mkt, res, ts?, late?}`
- On n'efface ni ne renomme jamais un champ ; on peut en ajouter.
- Pronos notés UNIQUEMENT pour les matchs pas encore commencés (`pas_commence()`). `ts` = heure d'enregistrement (UTC).
- `late: true` = noté après le début du match : exclu de tous les bilans. Les 11 du 20/12/2026 ont été posés à la main ; depuis le Lot 1 bis, le robot l'écrit lui-même (filet de sécurité) quand `ts` ≥ heure de début du match, uniquement pour les pronos qui ont un `ts`, et ne retire jamais un `late`.
- `m` : `g` but, `a` passe, `p` point ; `p` = proba du modèle (cote juste = 1/p)
- `odds` = meilleure cote US (un seul bookmaker) ; `mkt` = proba implicite moyenne US (cote moyenne = 1/mkt). But uniquement.
- `res` : `null` en attente, `1` réussi, `0` raté, `"absent"` n'a pas joué (exclu du bilan)
- Seuils d'enregistrement : `SEUILS` dans `update.py` (but 30 %, passe 35 %, point 55 %), joueurs ≥ 10 min de glace.

## Commandes
```bash
python3 scripts/update.py          # exécution locale (réseau vers api-web.nhle.com requis ; sans ODDS_API_KEY, garde les cotes existantes)
python3 -m py_compile scripts/update.py
python3 -m http.server -d docs 8000   # voir le site en local sur http://localhost:8000
```
Pas de dépendance externe : Python 3.12 standard uniquement.

## Publication
GitHub Pages, source = branche par défaut, dossier `/docs`. Le bot pousse aussi sur cette branche : faire `git pull --rebase` avant de pousser.
