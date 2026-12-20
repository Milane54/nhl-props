"""Mise à jour quotidienne des props NHL.

1. Récupère classement, calendrier du jour et stats des équipes qui jouent (API publique NHL).
2. Calcule P(but), P(passe), P(point) pour chaque joueur.
3. Enregistre les "pronos du modèle" (joueurs au-dessus des seuils) dans docs/picks.json.
4. Règle les pronos des jours passés en lisant les feuilles de match (boxscore).
"""
import json, math, os, sys, time, unicodedata, urllib.parse, urllib.request
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

API = "https://api-web.nhle.com/v1"
ROOT = os.path.join(os.path.dirname(__file__), "..", "docs")
SEUILS = {"g": 0.30, "a": 0.35, "p": 0.55}  # proba minimale pour qu'un joueur soit noté comme prono


def get(path):
    for essai in range(4):
        try:
            req = urllib.request.Request(API + path, headers={"User-Agent": "nhl-props/1.0"})
            with urllib.request.urlopen(req, timeout=30) as r:
                return json.load(r)
        except Exception as e:  # l'API coupe parfois : on réessaie
            if essai == 3:
                raise
            time.sleep(3 * (essai + 1))


def cle(nom):
    """« Connor McDavid » ou « C. McDavid » -> « c mcdavid » pour faire correspondre les noms."""
    nom = unicodedata.normalize("NFKD", nom).encode("ascii", "ignore").decode().lower().replace(".", " ")
    parts = nom.split()
    return (parts[0][0] + " " + " ".join(parts[1:])) if len(parts) > 1 else nom


def cotes(games, anciennes):
    """Cotes « buteur à tout moment » via The Odds API (bookmakers US). 1 crédit par match, une seule fois par match."""
    key = os.environ.get("ODDS_API_KEY")
    if not key:
        return anciennes
    base = "https://api.the-odds-api.com/v4/sports/icehockey_nhl"
    try:
        with urllib.request.urlopen(f"{base}/events?apiKey={urllib.parse.quote(key)}", timeout=30) as r:
            events = json.load(r)
    except Exception as e:
        print("cotes : liste des matchs indisponible", e)
        return anciennes
    out = dict(anciennes)
    for g in games:
        gid = str(g["id"])
        if out.get(gid):
            continue  # déjà récupérées : on économise les crédits
        ev = next((e for e in events if abs(datetime.fromisoformat(e["commence_time"].replace("Z", "+00:00")).timestamp()
                   - datetime.fromisoformat(g["t"].replace("Z", "+00:00")).timestamp()) < 3 * 3600
                   and g["hn"].split()[-1].lower() in e["home_team"].lower()), None)
        if not ev:
            continue
        try:
            url = f"{base}/events/{ev['id']}/odds?apiKey={urllib.parse.quote(key)}&regions=us&markets=player_goal_scorer_anytime&oddsFormat=decimal"
            with urllib.request.urlopen(url, timeout=30) as r:
                od = json.load(r)
        except Exception as e:
            print("cotes indisponibles pour", gid, e)
            continue
        prix = {}
        for bk in od.get("bookmakers", []):
            for mk in bk.get("markets", []):
                for o in mk.get("outcomes", []):
                    if o.get("name") == "No":
                        continue
                    joueur = o.get("description") or o.get("name")
                    if joueur and o.get("price", 0) > 1:
                        prix.setdefault(cle(joueur), []).append(o["price"])
        if prix:  # [meilleure cote, probabilité implicite moyenne, nb de bookmakers]
            out[gid] = {k: [max(v), round(sum(1 / x for x in v) / len(v), 4), len(v)] for k, v in prix.items()}
    return out


def lire(nom, defaut):
    try:
        with open(os.path.join(ROOT, nom), encoding="utf-8") as f:
            return json.load(f)
    except FileNotFoundError:
        return defaut


def ecrire(nom, data):
    with open(os.path.join(ROOT, nom), "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, separators=(",", ":"))


def moyennes(cs):
    """Moyennes par poste (F = attaquant, D = défenseur) : tirs/match, % réussite, passes/match."""
    s = {"F": [0, 0, 0, 0], "D": [0, 0, 0, 0]}
    for eq in cs.values():
        for p in eq["sk"]:
            g = s["D" if p[1] == "D" else "F"]
            g[0] += p[2]; g[1] += p[3]; g[2] += p[4]; g[3] += p[6]
    return {k: {"spg": v[3] / v[0], "sh": v[1] / v[3], "apg": v[2] / v[0]} for k, v in s.items()}


def modele(p, opp, home, teams, av, lg):
    """Même formule que la page : buts et passes attendus, puis P(au moins 1) = 1 - e^(-λ)."""
    _, pos, gp, g, a, _, s = p[:7]
    m = av["D" if pos == "D" else "F"]
    spg = (s + 3 * m["spg"]) / (gp + 3)              # tirs/match lissés
    sh = (g + 100 * m["sh"]) / (s + 100)             # % réussite lissé (100 tirs fictifs)
    o = teams[opp]
    oF = 1 + 0.5 * ((o["ga"] / o["gp"]) / lg - 1)    # défense adverse, pondérée à 50 %
    hF = 1.04 if home else 0.96                      # avantage domicile
    lg_ = spg * sh * oF * hF
    la = (a + 8 * m["apg"]) / (gp + 8) * oF * hF
    return {"g": 1 - math.exp(-lg_), "a": 1 - math.exp(-la), "p": 1 - math.exp(-(lg_ + la))}


def main():
    jour = datetime.now(ZoneInfo("America/New_York")).date()
    st = get("/standings/now")
    teams = {t["teamAbbrev"]["default"]: {
        "n": t["teamName"]["default"], "gp": t["gamesPlayed"], "gf": t["goalFor"], "ga": t["goalAgainst"],
        "w": t["wins"], "l": t["losses"], "ot": t["otLosses"],
        "l10": f'{t["l10Wins"]}-{t["l10Losses"]}-{t["l10OtLosses"]}'} for t in st["standings"]}
    sc = get(f"/schedule/{jour.isoformat()}")
    days = [{"date": d["date"], "games": [{"id": g["id"], "t": g["startTimeUTC"], "a": g["awayTeam"]["abbrev"],
             "h": g["homeTeam"]["abbrev"]} for g in d["games"]]} for d in sc["gameWeek"] if d["games"]][:2]

    cs = {}
    for ab in sorted({g[k] for d in days for g in d["games"] for k in "ah"}):
        s = get(f"/club-stats/{ab}/now")
        cs[ab] = {
            "sk": [[p["firstName"]["default"][0] + ". " + p["lastName"]["default"], p["positionCode"], p["gamesPlayed"],
                    p["goals"], p["assists"], p["points"], p["shots"], round(p.get("avgTimeOnIcePerGame") or 0),
                    p.get("powerPlayGoals", 0), p["playerId"]] for p in s["skaters"] if p["gamesPlayed"] >= 5],
            "go": [[g["firstName"]["default"][0] + ". " + g["lastName"]["default"], g.get("gamesStarted", 0),
                    round(g.get("savePercentage") or 0, 3)] for g in s["goalies"]]}

    ancien = lire("data.json", {})
    jour_games = [dict(g, hn=teams[g["h"]]["n"]) for d in days if d["date"] == jour.isoformat() for g in d["games"]]
    odds = {k: v for k, v in (ancien.get("odds") or {}).items() if any(str(g["id"]) == k for d in days for g in d["games"])}
    odds = cotes(jour_games, odds)

    ecrire("data.json", {"odds": odds, "updated": datetime.now(ZoneInfo("Europe/Paris")).strftime("%Y-%m-%d %H:%M"),
                         "standingsDate": st["standings"][0].get("date", jour.isoformat()),
                         "days": days, "teams": teams, "cs": cs})

    # --- pronos du modèle pour aujourd'hui (seulement le jour NHL courant) ---
    picks = lire("picks.json", [])
    deja = {x["id"] for x in picks}
    lg = sum(t["ga"] for t in teams.values()) / sum(t["gp"] for t in teams.values())
    av = moyennes(cs)
    ajoutes = 0
    for d in days:
        if d["date"] != jour.isoformat():
            continue
        for g in d["games"]:
            for ab, opp, home in ((g["a"], g["h"], 0), (g["h"], g["a"], 1)):
                for p in cs[ab]["sk"]:
                    if p[7] < 600:  # moins de 10 min de glace : ignoré
                        continue
                    pr = modele(p, opp, home, teams, av, lg)
                    for m, seuil in SEUILS.items():
                        pid = f'{g["id"]}-{p[9]}-{m}'
                        if pr[m] >= seuil and pid not in deja:
                            c = odds.get(str(g["id"]), {}).get(cle(p[0])) if m == "g" else None
                            picks.append({"odds": c[0] if c else None, "mkt": c[1] if c else None, "id": pid, "date": d["date"], "game": g["id"], "pid": p[9], "player": p[0],
                                          "team": ab, "opp": opp, "m": m, "p": round(pr[m], 4), "res": None})
                            deja.add(pid); ajoutes += 1

    # --- règlement des pronos des matchs terminés ---
    # complète la cote des pronos du jour notés avant la sortie des cotes
    for x in picks:
        if x["m"] == "g" and x.get("odds") is None and x["res"] is None:
            c = odds.get(str(x["game"]), {}).get(cle(x["player"]))
            if c:
                x["odds"], x["mkt"] = c[0], c[1]

    regles = 0
    for gid in sorted({x["game"] for x in picks if x["res"] is None}):
        try:
            bx = get(f"/gamecenter/{gid}/boxscore")
        except Exception:
            continue
        if bx.get("gameState") not in ("OFF", "FINAL"):
            continue
        stats = {}
        for side in ("awayTeam", "homeTeam"):
            for grp in ("forwards", "defense"):
                for p in bx.get("playerByGameStats", {}).get(side, {}).get(grp, []):
                    stats[p["playerId"]] = (p.get("goals", 0), p.get("assists", 0))
        for x in picks:
            if x["game"] != gid or x["res"] is not None:
                continue
            if x["pid"] not in stats:
                x["res"] = "absent"  # n'a pas joué : prono annulé, exclu du bilan
            else:
                g, a = stats[x["pid"]]
                x["res"] = int({"g": g, "a": a, "p": g + a}[x["m"]] >= 1)
            regles += 1

    ecrire("picks.json", picks)
    print(f"jour {jour} · {sum(len(d['games']) for d in days)} matchs · {ajoutes} pronos ajoutés · {regles} réglés")


if __name__ == "__main__":
    sys.exit(main())
