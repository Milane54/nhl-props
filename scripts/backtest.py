#!/usr/bin/env python3
"""Recalcul du modèle sur toute la saison (Lot 5d), lancé à la main par .github/workflows/backtest.yml.

Pour chaque jour de la saison régulière, on reconstitue les stats connues AVANT ce jour (en additionnant les feuilles
de match déjà jouées), puis on applique la formule du robot (modele() et moyennes() importées de update.py, jamais
recopiées) aux joueurs qui ont joué ce jour-là, et on compare au résultat réel.

- Aucune cote (les cotes passées sont payantes) : pas de ROI, seulement la calibration.
- Ne touche ni à data.json, ni à picks.json, ni aux archives : écrit seulement docs/backtest.json.
- Contrôle : les probas recalculées pour les jours présents dans docs/archives sont comparées à celles que le robot
  avait vraiment figées ce jour-là (résultat dans backtest.json → controle).

Format de docs/backtest.json :
  {genere, saison, du, au, matchs, controle: {jours, joueurs, ecart_max, part_05}, m: {g|a|p: [[n, somme_p, reussis, somme_brier] × 100 tranches de 1 point]}}
"""
import json, os, sys, time
from collections import defaultdict
from datetime import date, datetime, timedelta, timezone

sys.path.insert(0, os.path.dirname(__file__))
import update as U  # même get(), même modele(), même moyennes() que le robot horaire

MIN_MATCHS, MIN_GLACE = 5, 600   # mêmes règles que le robot : patineurs ≥ 5 matchs (club-stats) et ≥ 10 min de glace en moyenne
TERMINE = {"OFF", "FINAL"}


def sec(t):
    m, s = (t or "0:0").split(":")
    return int(m) * 60 + int(s)


def calendrier():
    """Matchs de saison régulière terminés, triés par jour NHL : {jour: [(id, ext, dom)]},
    et équipes au calendrier de chaque jour, matchs pas encore joués compris : {jour: {équipes}}."""
    equipes = sorted(e["teamAbbrev"]["default"] for e in U.get("/standings/now")["standings"])
    jours, vus, prevus = defaultdict(list), set(), defaultdict(set)
    for ab in equipes:
        for g in U.get(f"/club-schedule-season/{ab}/now").get("games", []):
            if g.get("gameType") == 2:
                prevus[g["gameDate"]] |= {g["awayTeam"]["abbrev"], g["homeTeam"]["abbrev"]}
            if g.get("gameType") != 2 or g.get("gameState") not in TERMINE or g["id"] in vus:
                continue
            vus.add(g["id"])
            jours[g["gameDate"]].append((g["id"], g["awayTeam"]["abbrev"], g["homeTeam"]["abbrev"]))
    return equipes, dict(sorted(jours.items())), prevus


def feuille(gid):
    """Buts, passes, tirs cadrés, temps de glace et poste de chaque patineur + score."""
    b = U.get(f"/gamecenter/{gid}/boxscore")
    out = {"s": {}, "pl": {}}
    for cote in ("awayTeam", "homeTeam"):
        ab = b[cote]["abbrev"]
        out["s"][ab] = b[cote].get("score", 0)
        for grp in ("forwards", "defense"):
            for p in b.get("playerByGameStats", {}).get(cote, {}).get(grp, []):
                out["pl"][p["playerId"]] = (ab, p.get("position", "D" if grp == "defense" else "C"), p.get("goals", 0),
                                            p.get("assists", 0), p.get("sog", 0), sec(p.get("toi")), (p.get("name") or {}).get("default", ""))
    return out


def lignes_cs(stats, equipes):
    """Comme cs[EQ].sk du robot : [nom, poste, matchs, buts, passes, points, tirs, temps_moyen_s, buts_PP, playerId]."""
    cs = {}
    for ab in equipes:
        sk = []
        for pid, x in stats[ab].items():
            if x["gp"] >= MIN_MATCHS:
                sk.append([x["nom"], x["pos"], x["gp"], x["g"], x["a"], x["g"] + x["a"], x["s"], round(x["toi"] / x["gp"]), 0, pid])
        cs[ab] = {"sk": sk}
    return cs


def main():
    archives = {}
    dossier = os.path.join(U.ROOT, "archives")
    if os.path.isdir(dossier):
        for f in sorted(os.listdir(dossier)):
            archives.update(json.load(open(os.path.join(dossier, f), encoding="utf-8")))
    equipes, jours, prevus = calendrier()
    print(f"{sum(len(v) for v in jours.values())} matchs terminés sur {len(jours)} jours")

    stats = {ab: defaultdict(lambda: {"gp": 0, "g": 0, "a": 0, "s": 0, "toi": 0, "pos": "C", "nom": ""}) for ab in equipes}
    eq = {ab: {"gp": 0, "ga": 0} for ab in equipes}
    m = {k: [[0, 0.0, 0, 0.0] for _ in range(100)] for k in "gap"}
    ecarts, details, n_matchs, echecs = [], [], 0, 0
    liste = list(jours)
    for i, jour in enumerate(liste):
        feuilles = {}
        for gid, a, h in jours[jour]:
            try:
                feuilles[gid] = feuille(gid)
            except Exception as e:
                echecs += 1
                print("feuille illisible", gid, e)
                if echecs >= 10:
                    sys.exit("trop d'échecs : API NHL indisponible, rien n'est écrit")
        # --- prédictions avec les stats d'AVANT ce jour (comme le robot avant le coup d'envoi) ---
        joue = [g for g in jours[jour] if g[0] in feuilles]
        demain = prevus.get((date.fromisoformat(jour) + timedelta(days=1)).isoformat(), set())   # comme le robot : le jour suivant au calendrier
        lg = None
        if all(eq[ab]["gp"] for ab in equipes):   # il faut au moins un match par équipe pour la défense adverse
            lg = sum(t["ga"] for t in eq.values()) / sum(t["gp"] for t in eq.values())
            # moyennes par poste : comme le robot, sur les équipes qui jouent aujourd'hui et demain
            presentes = sorted({x for g in joue for x in g[1:]} | demain)
            try:
                av = U.moyennes(lignes_cs(stats, presentes))
            except ZeroDivisionError:   # début de saison : pas encore de joueur à 5 matchs à un poste
                av = None
        else:
            av = None
        if av:
            cs = lignes_cs(stats, sorted({x for g in joue for x in g[1:]}))
            for gid, a, h in joue:
                F = feuilles[gid]
                ref = archives.get(str(gid), {}).get("pre", {})
                for ab, opp, dom in ((a, h, 0), (h, a, 1)):
                    for p in cs[ab]["sk"]:
                        if p[7] < MIN_GLACE:
                            continue
                        pr = U.modele(p, opp, dom, eq, av, lg)
                        vrai = ref.get(str(p[9]))
                        if vrai:   # contrôle contre les probas vraiment figées par le robot
                            ecarts.append(max(abs(pr["g"] - vrai[0]), abs(pr["a"] - vrai[1]), abs(pr["p"] - vrai[2])))
                            details.append((round(ecarts[-1], 4), jour, gid, p[9], p[0], p[2:8], [round(pr[k], 4) for k in "gap"], vrai))
                        r = F["pl"].get(p[9])
                        if not r or r[0] != ab:   # n'a pas joué ce match (blessé, écarté) : pas compté, comme « absent »
                            continue
                        n = {"g": r[2], "a": r[3], "p": r[2] + r[3]}
                        for k in "gap":
                            y = int(n[k] >= 1)
                            c = m[k][min(99, int(pr[k] * 100))]
                            c[0] += 1; c[1] += pr[k]; c[2] += y; c[3] += (pr[k] - y) ** 2
            n_matchs += len(joue)
        # --- puis on ajoute les matchs du jour aux stats ---
        for gid, a, h in joue:
            F = feuilles[gid]
            for ab, autre in ((a, h), (h, a)):
                eq[ab]["gp"] += 1; eq[ab]["ga"] += F["s"].get(autre, 0)
            for pid, (ab, pos, g, a_, s, toi, nom) in F["pl"].items():
                if ab not in stats:
                    continue
                x = stats[ab][pid]
                x["gp"] += 1; x["g"] += g; x["a"] += a_; x["s"] += s; x["toi"] += toi; x["pos"] = pos; x["nom"] = nom
        if i % 10 == 0:
            print(jour, sum(len(v) for v in list(jours.values())[:i + 1]), "matchs lus")

    for k in m:   # arrondis pour garder le fichier petit
        m[k] = [[c[0], round(c[1], 3), c[2], round(c[3], 3)] for c in m[k]]
    part = sum(e <= 0.005 for e in ecarts) / len(ecarts) if ecarts else None
    out = {"genere": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%MZ"), "du": liste[0] if liste else None, "au": liste[-1] if liste else None,
           "matchs": n_matchs, "controle": {"joueurs": len(ecarts), "ecart_max": round(max(ecarts), 4) if ecarts else None,
                                            "part_05": round(part, 4) if part is not None else None}, "m": m}
    U.ecrire("backtest.json", out)
    vus_ref = {k for k, v in archives.items() if v.get("pre")}
    print(f"\ncontrôle : matchs archivés avec probas {len(vus_ref)}, joueurs de l'archive non retrouvés "
          f"{sum(len(archives[k]['pre']) for k in vus_ref) - len(ecarts)}")
    for d in sorted(details, reverse=True)[:8]:
        print("  plus gros écarts :", d)
    print(f"\n{n_matchs} matchs recalculés · prédictions but {sum(c[0] for c in m['g'])} · contrôle : {len(ecarts)} joueurs comparés, "
          f"{part and round(part * 100, 1)} % à moins de 0,5 point, écart max {out['controle']['ecart_max']}")


if __name__ == "__main__":
    main()
