# Props NHL

Probabilités de but, passe et point pour chaque joueur NHL, mises à jour automatiquement chaque jour par GitHub Actions.

- `scripts/update.py` : récupère les données de l'API NHL, calcule les probabilités, note les pronos du modèle et règle ceux des matchs terminés.
- `.github/workflows/update.yml` : lance le script vers 14h et 22h (heure de Paris).
- `docs/` : le site (GitHub Pages).
