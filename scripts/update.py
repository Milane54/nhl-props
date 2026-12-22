"""Mise à jour quotidienne des props NHL.

1. Récupère classement, calendrier du jour et stats des équipes qui jouent (API publique NHL).
2. Calcule P(but), P(passe), P(point) pour chaque joueur.
3. Enregistre les "pronos du modèle" (joueurs au-dessus des seuils) dans docs/picks.json.
4. Règle les pronos des jours passés en lisant les feuilles de match (boxscore).
"""
import json, math, os, sys, time, unicodedata, urllib.parse, urllib.request
from datetime import date, datetime, timedelta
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


def credits_lus(r, credits):
    """Lit les en-têtes de The Odds API qui donnent les crédits restants et utilisés ce mois-ci."""
    reste, utilise = r.headers.get("x-requests-remaining"), r.headers.get("x-requests-used")
    if reste is not None:
        credits.update({"left": int(float(reste)), "used": int(float(utilise or 0)),
                        "at": datetime.now(ZoneInfo("Europe/Paris")).strftime("%Y-%m-%d %H:%M")})


FENETRE_COTES = 6 * 3600   # on ne cherche les cotes d'un match que dans les 6 h avant son début
ESSAIS_MAX = 2             # au plus 2 appels payants par match (si les cotes ne sont pas encore publiées)
RESERVE_CREDITS = 15       # en dessous, plus aucun appel payant (sécurité du budget mensuel)


def cotes(games, anciennes, credits, essais, maintenant):
    """Cotes « buteur à tout moment » via The Odds API (bookmakers US). 1 crédit par appel.
    Un match n'est payé qu'une fois : dès qu'on a ses cotes, elles sont gardées (cache `odds`).
    Garde-fous pour le passage horaire :
      - seulement les matchs pas encore commencés et qui commencent dans moins de 6 h ;
      - au plus ESSAIS_MAX appels par match (compteur `essais`, enregistré dans data.json → oddsTry) ;
      - plus d'appel si les crédits restants passent sous RESERVE_CREDITS.
    `credits` est mis à jour avec les crédits restants lus dans les réponses (la liste des matchs est gratuite)."""
    key = os.environ.get("ODDS_API_KEY")
    if not key:
        return anciennes
    if credits.get("left") is not None and credits["left"] < RESERVE_CREDITS:
        print("cotes : réserve de crédits atteinte, aucun appel payant")
        return anciennes
    eligibles = [g for g in games if not anciennes.get(str(g["id"])) and pas_commence(g, maintenant)
                 and (debut(g) - maintenant).total_seconds() <= FENETRE_COTES
                 and essais.get(str(g["id"]), 0) < ESSAIS_MAX]
    if not eligibles:
        return anciennes  # rien à chercher : on n'appelle même pas la liste des matchs
    base = "https://api.the-odds-api.com/v4/sports/icehockey_nhl"
    try:
        with urllib.request.urlopen(f"{base}/events?apiKey={urllib.parse.quote(key)}", timeout=30) as r:
            credits_lus(r, credits)
            events = json.load(r)
    except Exception as e:
        print("cotes : liste des matchs indisponible", e)
        return anciennes
    out = dict(anciennes)
    for g in eligibles:
        gid = str(g["id"])
        if credits.get("left") is not None and credits["left"] < RESERVE_CREDITS:
            break
        ev = next((e for e in events if abs(datetime.fromisoformat(e["commence_time"].replace("Z", "+00:00")).timestamp()
                   - datetime.fromisoformat(g["t"].replace("Z", "+00:00")).timestamp()) < 3 * 3600
                   and g["hn"].split()[-1].lower() in e["home_team"].lower()), None)
        if not ev:
            continue
        essais[gid] = essais.get(gid, 0) + 1  # compté avant l'appel : un appel en erreur peut aussi coûter
        try:
            url = f"{base}/events/{ev['id']}/odds?apiKey={urllib.parse.quote(key)}&regions=us&markets=player_goal_scorer_anytime&oddsFormat=decimal"
            with urllib.request.urlopen(url, timeout=30) as r:
                credits_lus(r, credits)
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


def archiver(data, jours):
    """Archive des matchs terminés (Lot 5a), pour que la fiche match garde les probas après le délai de data.json.
    docs/archives/AAAA-MM.json (mois du jour NHL) = {gameId: {d, t, a, h, s, pre, odds, pl, n}} :
    probas figées avant le match (pre), cotes relevées (odds), score et buts/passes de chaque joueur (pl),
    noms des joueurs de la feuille de match (n = {playerId: [nom, équipe]}).
    Uniquement des données déjà calculées ou payées : aucun appel en plus. Un match déjà archivé est réécrit
    avec les mêmes valeurs (idempotent). Rien n'est jamais effacé."""
    os.makedirs(os.path.join(ROOT, "archives"), exist_ok=True)
    par_mois, n = {}, 0
    for d in jours:
        for g in d["games"]:
            k = str(g["id"])
            r = data["res"].get(k)
            if not r or not (data["pre"].get(k) or data["odds"].get(k)):
                continue
            par_mois.setdefault(d["date"][:7], {})[k] = {"d": d["date"], "t": g["t"], "a": g["a"], "h": g["h"], "s": r["s"],
                                                         "pre": data["pre"].get(k, {}), "odds": data["odds"].get(k, {}), "pl": r["pl"], "n": r.get("n", {})}
    for mois, nouveaux in par_mois.items():
        nom = f"archives/{mois}.json"
        A = lire(nom, {})
        avant = json.dumps(A, sort_keys=True)
        for k, v in nouveaux.items():  # garder les noms déjà archivés si un vieux résultat n'en a pas
            if not v["n"] and A.get(k, {}).get("n"):
                v["n"] = A[k]["n"]
        A.update(nouveaux)
        if json.dumps(A, sort_keys=True) != avant:
            ecrire(nom, A)
            n += sum(1 for k in nouveaux)
    return n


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


A_VENIR = {"FUT", "PRE"}          # états NHL d'un match pas encore commencé
TERMINE = {"OFF", "FINAL"}         # états NHL d'un match terminé


def debut(g):
    return datetime.fromisoformat(g["t"].replace("Z", "+00:00"))


def pas_commence(g, maintenant):
    """Vrai seulement si le match n'a pas commencé : état NHL « à venir » ET heure de début dans le futur."""
    return g.get("st", "FUT") in A_VENIR and debut(g) > maintenant


def derniers_matchs(equipes, jour, vieux):
    """Pour chaque équipe : joueurs alignés lors de son dernier match terminé AVANT aujourd'hui (feuille de match NHL).
    Sert à ne pas noter de prono sur un joueur absent ce jour-là (blessé ou écarté, souvent encore absent).
    Relu tel quel dans data.json (der) le reste de la journée : 2 appels gratuits par équipe et par jour.
    Si l'API ne répond pas, l'équipe n'est pas filtrée (on ne bloque jamais les pronos sur une panne)."""
    der = {}
    for ab in equipes:
        v = vieux.get(ab)
        if v and v.get("jour") == jour:
            der[ab] = v
            continue
        try:
            cal = get(f"/club-schedule-season/{ab}/now").get("games", [])
            prec = sorted((g for g in cal if g.get("gameType") in (2, 3) and g.get("gameState") in TERMINE and g.get("gameDate", "9") < jour),
                          key=lambda g: g["startTimeUTC"])
            if not prec:
                continue
            g = prec[-1]
            b = get(f"/gamecenter/{g['id']}/boxscore")
            s = b["playerByGameStats"]["awayTeam" if b["awayTeam"]["abbrev"] == ab else "homeTeam"]
            pl = sorted(x["playerId"] for k in ("forwards", "defense", "goalies") for x in s.get(k, []))
            if len(pl) >= 15:  # feuille complète seulement (18 patineurs + 2 gardiens en temps normal)
                der[ab] = {"jour": jour, "id": g["id"], "date": g["gameDate"], "pl": pl}
        except Exception as e:
            print("dernier match indisponible", ab, e)
    return der


LEADERS_PAT = ("goals", "assists", "points")
LEADERS_GAR = ("wins", "savePctg", "goalsAgainstAverage")


def ligue(equipes, jour, vieux):
    """Données de toute la ligue pour les pages Classements et Leaders, calculées une fois par jour (relues ensuite) :
    - forme : 10 derniers résultats de saison régulière de chaque équipe, du plus ancien au plus récent
      (V victoire, D défaite, P défaite en prolongation ou aux tirs au but), depuis /club-schedule-season (32 appels gratuits) ;
    - leaders : top 20 patineurs (buts, passes, points) et gardiens (victoires, % d'arrêts, moyenne), [playerId, nom, équipe, valeur, poste].
    Indépendant des pronos : en cas de panne on garde l'ancien contenu (ou rien), sans autre conséquence."""
    if vieux.get("jour") == jour and vieux.get("forme") and vieux.get("leaders"):
        return vieux
    out = {"jour": jour, "forme": dict(vieux.get("forme") or {}), "leaders": dict(vieux.get("leaders") or {})}
    echecs = 0
    for ab in equipes:
        if echecs >= 3:  # API en panne : on n'insiste pas (chaque échec coûte jusqu'à 18 s, le robot a 10 min en tout)
            break
        try:
            cal = get(f"/club-schedule-season/{ab}/now").get("games", [])
        except Exception as e:
            print("calendrier indisponible", ab, e)
            echecs += 1
            continue
        f = ""
        for g in sorted((g for g in cal if g.get("gameType") == 2 and g.get("gameState") in TERMINE), key=lambda g: g["startTimeUTC"])[-10:]:
            moi, eux = (g["awayTeam"], g["homeTeam"]) if g["awayTeam"]["abbrev"] == ab else (g["homeTeam"], g["awayTeam"])
            f += "V" if moi.get("score", 0) > eux.get("score", 0) else "P" if (g.get("gameOutcome") or {}).get("lastPeriodType") in ("OT", "SO") else "D"
        out["forme"][ab] = f
    for chemin, cats in (("skater", LEADERS_PAT), ("goalie", LEADERS_GAR)):
        try:
            d = get(f"/{chemin}-stats-leaders/current?categories={','.join(cats)}&limit=20")
            for c in cats:
                out["leaders"][c] = [[x["id"], x["firstName"]["default"][0] + ". " + x["lastName"]["default"], x.get("teamAbbrev"),
                                      round(x["value"], 4), x.get("position")] for x in d.get(c, [])]
        except Exception as e:
            print("leaders indisponibles", chemin, e)
    return out


MOUV_JOURS = 60      # mouvements gardés dans transactions.json : 60 derniers jours
MOUV_MAX_EQUIPE = 8  # plus de 8 changements dans une équipe en un jour = réponse douteuse de l'API : on ignore l'équipe ce jour-là


def effectifs(equipes, jour, vieux):
    """Mouvements d'effectif DÉTECTÉS (pas une liste officielle) : une fois par jour, effectif actuel des 32 équipes
    (/roster/{EQ}/current, 32 appels gratuits) comparé à celui de la veille.
    - un joueur qui quitte l'équipe A et apparaît chez B le même jour : « transfert » A → B ;
    - un joueur qui apparaît seulement : « arrivée » (rappel de la ligue mineure, signature, retour…) ;
    - un joueur qui disparaît seulement : « départ » (envoi en ligue mineure, longue blessure, échange…).
    Le premier jour (ou pour une équipe sans relevé de la veille) sert de point de départ : aucun mouvement.
    Une équipe dont l'effectif n'a pas pu être lu garde son ancien relevé, sans mouvement inventé.
    Le jour n'est noté comme fait (jour) que si au moins 30 équipes ont été lues : sinon on réessaie au passage suivant
    (les équipes déjà relues ce jour-là ne donnent plus de mouvement, rien n'est compté deux fois).
    Fichier séparé de data.json : {jour, debut (premier relevé), effectifs: {EQ: {id: [nom, poste, numéro]}}, mouvements: [...]}."""
    if vieux.get("jour") == jour:
        return None  # déjà fait aujourd'hui : rien à réécrire
    avant = vieux.get("effectifs") or {}
    apres, lus, echecs = dict(avant), [], 0
    for ab in equipes:
        if echecs >= 3:  # API en panne : on n'insiste pas
            break
        try:
            r = get(f"/roster/{ab}/current")
            ro = {str(p["id"]): [p["firstName"]["default"][0] + ". " + p["lastName"]["default"], p.get("positionCode"), p.get("sweaterNumber")]
                  for k in ("forwards", "defensemen", "goalies") for p in r.get(k, [])}
        except Exception as e:
            print("effectif indisponible", ab, e)
            echecs += 1
            continue
        if len(ro) < 15:  # réponse incomplète : on ne s'en sert pas
            print("effectif incomplet ignoré", ab, len(ro))
            continue
        apres[ab] = ro
        lus.append(ab)
    partis, arrives = {}, {}
    for ab in lus:
        if ab not in avant:
            continue
        a, b = set(avant[ab]), set(apres[ab])
        if len(a ^ b) > MOUV_MAX_EQUIPE:
            print("trop de changements, ignorés", ab, len(a ^ b))
            continue
        for i in a - b:
            partis[i] = (ab, avant[ab][i])
        for i in b - a:
            arrives[i] = (ab, apres[ab][i])
    nouveaux = []
    for i in sorted(set(partis) | set(arrives)):
        de, vers = partis.get(i), arrives.get(i)
        nom, poste = (vers or de)[1][0], (vers or de)[1][1]
        nouveaux.append({"d": jour, "pid": int(i), "nom": nom, "pos": poste, "de": de[0] if de else None, "vers": vers[0] if vers else None,
                         "type": "transfert" if de and vers else "arrivee" if vers else "depart"})
    if not lus:
        return None  # rien lu (API en panne) : on garde le fichier tel quel et on réessaiera
    limite = (date.fromisoformat(jour) - timedelta(days=MOUV_JOURS)).isoformat()
    anciens = [m for m in vieux.get("mouvements") or [] if m["d"] >= limite]
    return {"jour": jour if len(lus) >= len(equipes) - 2 else vieux.get("jour"), "debut": vieux.get("debut") or jour,
            "effectifs": apres, "mouvements": nouveaux + anciens}


def main():
    maintenant = datetime.now(ZoneInfo("UTC"))
    jour = datetime.now(ZoneInfo("America/New_York")).date()
    st = get("/standings/now")
    teams = {t["teamAbbrev"]["default"]: {
        "n": t["teamName"]["default"], "gp": t["gamesPlayed"], "gf": t["goalFor"], "ga": t["goalAgainst"],
        "w": t["wins"], "l": t["losses"], "ot": t["otLosses"],
        "l10": f'{t["l10Wins"]}-{t["l10Losses"]}-{t["l10OtLosses"]}',
        # classement (page Classements, mode secours) : division, conférence, rangs, points, victoires, séries, domicile / extérieur
        "div": t.get("divisionName"), "conf": t.get("conferenceName"), "dseq": t.get("divisionSequence"), "cseq": t.get("conferenceSequence"),
        "lseq": t.get("leagueSequence"), "wc": t.get("wildcardSequence"), "pts": t.get("points"), "pp": t.get("pointPctg"),
        "rw": t.get("regulationWins"), "row": t.get("regulationPlusOtWins"), "sow": t.get("shootoutWins"),
        "sk": f'{t.get("streakCode") or ""}{t.get("streakCount") or ""}',
        "dom": f'{t.get("homeWins")}-{t.get("homeLosses")}-{t.get("homeOtLosses")}', "ext": f'{t.get("roadWins")}-{t.get("roadLosses")}-{t.get("roadOtLosses")}'}
        for t in st["standings"]}
    sc = get(f"/schedule/{jour.isoformat()}")

    def match(g):
        """Un match du calendrier : id, heure, équipes, état (st) et score s'il a commencé (sa = extérieur, sh = domicile)."""
        m = {"id": g["id"], "t": g["startTimeUTC"], "a": g["awayTeam"]["abbrev"], "h": g["homeTeam"]["abbrev"],
             "st": g.get("gameState", "FUT")}
        if "score" in g["awayTeam"] and "score" in g["homeTeam"]:
            m["sa"], m["sh"] = g["awayTeam"]["score"], g["homeTeam"]["score"]
        return m

    days = [{"date": d["date"], "games": [match(g) for g in d["games"]]} for d in sc["gameWeek"] if d["games"]][:2]
    ancien = lire("data.json", {})

    # --- matchs d'hier (jour NHL précédent) : affichés par la page Matchs quand le direct est indisponible ---
    hier = (jour - timedelta(days=1)).isoformat()
    try:
        veille = {"date": hier, "games": [match(g) for g in get(f"/score/{hier}").get("games", [])]}
    except Exception as e:  # l'API coupe : on garde la veille déjà enregistrée si c'est la bonne date
        print("veille indisponible", e)
        veille = ancien.get("veille") if (ancien.get("veille") or {}).get("date") == hier else {"date": hier, "games": []}
    # ids gardés dans data.json : hier, aujourd'hui, demain (probas figées, résultats et cotes d'hier conservés un jour de plus)
    ids = {str(g["id"]) for d in days + [veille] for g in d["games"]}

    cs = {}
    for ab in sorted({g[k] for d in days for g in d["games"] for k in "ah"}):
        s = get(f"/club-stats/{ab}/now")
        cs[ab] = {
            "sk": [[p["firstName"]["default"][0] + ". " + p["lastName"]["default"], p["positionCode"], p["gamesPlayed"],
                    p["goals"], p["assists"], p["points"], p["shots"], round(p.get("avgTimeOnIcePerGame") or 0),
                    p.get("powerPlayGoals", 0), p["playerId"]] for p in s["skaters"] if p["gamesPlayed"] >= 5],
            "go": [[g["firstName"]["default"][0] + ". " + g["lastName"]["default"], g.get("gamesStarted", 0),
                    round(g.get("savePercentage") or 0, 3)] for g in s["goalies"]]}

    # joueurs alignés au dernier match de chaque équipe du jour (filtre des pronos, voir derniers_matchs)
    der = derniers_matchs(sorted({g[k] for d in days if d["date"] == jour.isoformat() for g in d["games"] for k in "ah"}),
                          jour.isoformat(), ancien.get("der") or {})

    lg_data = ligue(sorted(teams), jour.isoformat(), ancien.get("ligue") or {})
    try:  # mouvements d'effectif détectés (page équipe et page joueur) : indépendants des pronos, une panne ne bloque rien
        tr = effectifs(sorted(teams), jour.isoformat(), lire("transactions.json", {}))
        if tr:
            ecrire("transactions.json", tr)
            print(f"effectifs : {len(tr['effectifs'])} équipes, {sum(m['d'] == jour.isoformat() for m in tr['mouvements'])} mouvements détectés aujourd'hui"
                  + ("" if tr["jour"] == jour.isoformat() else " (incomplet : nouvel essai au prochain passage)"))
    except Exception as e:
        print("mouvements d'effectif indisponibles", e)

    jour_games = [dict(g, hn=teams[g["h"]]["n"]) for d in days if d["date"] == jour.isoformat() for g in d["games"]]
    odds = {k: v for k, v in (ancien.get("odds") or {}).items() if k in ids}
    credits = dict(ancien.get("credits") or {})
    essais = {k: v for k, v in (ancien.get("oddsTry") or {}).items() if k in ids}  # appels payants déjà faits par match
    odds = cotes(jour_games, odds, credits, essais, maintenant)

    # --- probabilités « avant-match » figées ---
    # Tant qu'un match n'a pas commencé, on (re)calcule et on garde les probas de chaque joueur.
    # Dès qu'il commence, on ne les touche plus : la page affiche ce que le modèle disait AVANT le match,
    # et pas des probas recalculées avec des stats qui incluent déjà ce match.
    lg = sum(t["ga"] for t in teams.values()) / sum(t["gp"] for t in teams.values())
    av = moyennes(cs)
    pre = {k: v for k, v in (ancien.get("pre") or {}).items() if k in ids}
    for d in days:
        for g in d["games"]:
            if not pas_commence(g, maintenant):
                continue
            figees = {}
            for ab, opp, home in ((g["a"], g["h"], 0), (g["h"], g["a"], 1)):
                for p in cs[ab]["sk"]:
                    if p[7] < 600:
                        continue
                    pr = modele(p, opp, home, teams, av, lg)
                    figees[str(p[9])] = [round(pr["g"], 4), round(pr["a"], 4), round(pr["p"], 4)]
            pre[str(g["id"])] = figees

    data = {"odds": odds, "updated": datetime.now(ZoneInfo("Europe/Paris")).strftime("%Y-%m-%d %H:%M"),
            "standingsDate": st["standings"][0].get("date", jour.isoformat()),
            "days": days, "veille": veille, "teams": teams, "cs": cs, "pre": pre, "credits": credits, "oddsTry": essais, "der": der, "ligue": lg_data,
            "res": {k: v for k, v in (ancien.get("res") or {}).items() if k in ids}}
    ecrire("data.json", data)  # écrit une première fois : si la suite plante, les données du jour sont quand même là

    # --- pronos du modèle pour aujourd'hui : UNIQUEMENT les matchs pas encore commencés ---
    picks = lire("picks.json", [])
    deja = {x["id"] for x in picks}
    ajoutes = ignores = evites = 0
    for d in days:
        if d["date"] != jour.isoformat():
            continue
        for g in d["games"]:
            if not pas_commence(g, maintenant):
                ignores += 1
                continue
            for ab, opp, home in ((g["a"], g["h"], 0), (g["h"], g["a"], 1)):
                for p in cs[ab]["sk"]:
                    if p[7] < 600:  # moins de 10 min de glace : ignoré
                        continue
                    pr = modele(p, opp, home, teams, av, lg)
                    # absent du dernier match de son équipe : pas de prono (les probas restent affichées sur le site)
                    if ab in der and p[9] not in der[ab]["pl"]:
                        evites += any(pr[m] >= seuil and f'{g["id"]}-{p[9]}-{m}' not in deja for m, seuil in SEUILS.items())
                        continue
                    for m, seuil in SEUILS.items():
                        pid = f'{g["id"]}-{p[9]}-{m}'
                        if pr[m] >= seuil and pid not in deja:
                            c = odds.get(str(g["id"]), {}).get(cle(p[0])) if m == "g" else None
                            picks.append({"odds": c[0] if c else None, "mkt": c[1] if c else None, "id": pid, "date": d["date"], "game": g["id"], "pid": p[9], "player": p[0],
                                          "team": ab, "opp": opp, "m": m, "p": round(pr[m], 4), "res": None,
                                          "ts": maintenant.strftime("%Y-%m-%dT%H:%M:%SZ")})  # heure d'enregistrement
                            deja.add(pid); ajoutes += 1

    # --- pronos tardifs ---
    # Filet de sécurité : un prono dont l'heure d'enregistrement (ts) est postérieure ou égale au début
    # du match est marqué late: true (exclu de tous les bilans). Ne s'applique qu'aux pronos qui ont un ts ;
    # on ne retire jamais un late existant.
    debuts = {g["id"]: debut(g) for d in days for g in d["games"]}
    tardifs = 0
    for x in picks:
        if x.get("ts") and not x.get("late") and x["game"] in debuts:
            if datetime.fromisoformat(x["ts"].replace("Z", "+00:00")) >= debuts[x["game"]]:
                x["late"] = True; tardifs += 1

    # --- règlement des pronos des matchs terminés ---
    # complète la cote des pronos du jour notés avant la sortie des cotes
    for x in picks:
        if x["m"] == "g" and x.get("odds") is None and x["res"] is None:
            c = odds.get(str(x["game"]), {}).get(cle(x["player"]))
            if c:
                x["odds"], x["mkt"] = c[0], c[1]

    # Feuilles de match à lire : matchs avec des pronos en attente + matchs terminés affichés sur le site
    a_lire = {x["game"] for x in picks if x["res"] is None}
    a_lire |= {g["id"] for d in days + [veille] for g in d["games"] if g["st"] in TERMINE and not data["res"].get(str(g["id"]), {}).get("n")}  # sans noms (lus avant le Lot 5a) : relus une fois, gratuit
    regles = 0
    for gid in sorted(a_lire):
        try:
            bx = get(f"/gamecenter/{gid}/boxscore")
        except Exception:
            continue
        if bx.get("gameState") not in TERMINE:
            continue
        stats, noms = {}, {}
        for side in ("awayTeam", "homeTeam"):
            for grp in ("forwards", "defense"):
                for p in bx.get("playerByGameStats", {}).get(side, {}).get(grp, []):
                    stats[p["playerId"]] = (p.get("goals", 0), p.get("assists", 0))
                    noms[str(p["playerId"])] = [(p.get("name") or {}).get("default", ""), bx.get(side, {}).get("abbrev", "")]
        if str(gid) in ids:  # résultat affiché sur la page : buts et passes de chaque joueur
            data["res"][str(gid)] = {"s": [bx.get("awayTeam", {}).get("score"), bx.get("homeTeam", {}).get("score")],
                                     "pl": {str(k): list(v) for k, v in stats.items()}, "n": noms}
        for x in picks:
            if x["game"] != gid or x["res"] is not None:
                continue
            if x["pid"] not in stats:
                x["res"] = "absent"  # n'a pas joué : prono annulé, exclu du bilan
            else:
                g, a = stats[x["pid"]]
                x["res"] = int({"g": g, "a": a, "p": g + a}[x["m"]] >= 1)
            regles += 1

    ecrire("data.json", data)
    ecrire("picks.json", picks)
    try:  # archive des matchs terminés (fiche match après le délai de data.json) : une panne ne bloque rien
        arch = archiver(data, days + [veille])
    except Exception as e:
        arch = 0
        print("archive indisponible", e)
    print(f"jour {jour} · {sum(len(d['games']) for d in days)} matchs · {ajoutes} pronos ajoutés · {evites} joueurs écartés (absents du dernier match) · "
          f"{ignores} matchs déjà commencés ignorés · {tardifs} marqués late · {regles} réglés · {arch} matchs archivés · crédits restants {credits.get('left', '?')}")


if __name__ == "__main__":
    sys.exit(main())
