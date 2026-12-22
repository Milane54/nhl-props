"""Test hors-ligne de scripts/update.py : fausse API NHL (construite depuis tests/fixtures/data.json, instantané figé)
et fausse The Odds API. Ne touche pas aux vrais fichiers : travaille sur une copie de docs/ dans un dossier temporaire.
Lancer : python3 tests/test_update.py"""
import json, os, shutil, sys, io, tempfile
from datetime import datetime, timezone
REPO = os.path.abspath(os.path.join(os.path.dirname(__file__), "..")); W = os.path.join(tempfile.mkdtemp(), "docs")
sys.path.insert(0, REPO + "/scripts")
import update as U

D0 = json.load(open(REPO + "/tests/fixtures/data.json"))   # instantané figé du 20/12 à 22h06 UTC
NOW = datetime(2026, 12, 20, 19, 30, tzinfo=timezone.utc)
class FDT(datetime):
    @classmethod
    def now(cls, tz=None): return NOW.astimezone(tz) if tz else NOW.replace(tzinfo=None)
U.datetime = FDT

def fake_get(path):
    if path == "/standings/now":
        return {"standings": [{"teamAbbrev": {"default": k}, "teamName": {"default": t["n"]}, "gamesPlayed": t["gp"],
                "goalFor": t["gf"], "goalAgainst": t["ga"], "wins": t["w"], "losses": t["l"], "otLosses": t["ot"],
                "l10Wins": 5, "l10Losses": 3, "l10OtLosses": 2, "date": "2026-12-20"} for k, t in D0["teams"].items()]}
    if path.startswith("/score/"):   # matchs d'hier : réponse réelle enregistrée dans tests/fixtures
        return json.load(open(f"{REPO}/tests/fixtures/v1{path}.json"))
    if path.startswith("/schedule/"):
        def g(x):
            a, h = {"abbrev": x["a"]}, {"abbrev": x["h"]}
            if "sa" in x: a["score"], h["score"] = x["sa"], x["sh"]
            return {"id": x["id"], "startTimeUTC": x["t"], "awayTeam": a, "homeTeam": h, "gameState": x["st"]}
        return {"gameWeek": [{"date": d["date"], "games": [g(x) for x in d["games"]]} for d in D0["days"]]}
    if path.startswith("/club-stats/"):
        ab = path.split("/")[2]; cs = D0["cs"][ab]
        return {"skaters": [{"firstName": {"default": p[0][0]}, "lastName": {"default": p[0][3:]}, "positionCode": p[1],
                 "gamesPlayed": p[2], "goals": p[3], "assists": p[4], "points": p[5], "shots": p[6],
                 "avgTimeOnIcePerGame": p[7], "powerPlayGoals": p[8], "playerId": p[9]} for p in cs["sk"]],
                "goalies": [{"firstName": {"default": "X"}, "lastName": {"default": "Y"}, "gamesStarted": 1, "savePercentage": .9}]}
    if "/boxscore" in path:
        gid = int(path.split("/")[2])
        st = next((x["st"] for d in D0["days"] for x in d["games"] if x["id"] == gid), "OFF")
        return {"gameState": st, "awayTeam": {"score": 1}, "homeTeam": {"score": 2}, "playerByGameStats": {}}
    raise AssertionError(path)
U.get = fake_get

CALLS = []
class Resp(io.BytesIO):
    def __init__(self, obj, left): super().__init__(json.dumps(obj).encode()); self.headers = {"x-requests-remaining": str(left), "x-requests-used": "0"}
    def __enter__(self): return self
    def __exit__(self, *a): pass
STATE = {"left": 400}
def fake_urlopen(url, timeout=30):
    if "/events?" in url:
        return Resp([{"id": "ev" + x["h"], "commence_time": x["t"], "home_team": D0["teams"][x["h"]]["n"]} for d in D0["days"] for x in d["games"]], STATE["left"])
    CALLS.append(url.split("/events/")[1].split("/")[0]); STATE["left"] -= 1
    return Resp({"bookmakers": []}, STATE["left"])   # cotes pas encore publiées
U.urllib.request.urlopen = fake_urlopen
os.environ["ODDS_API_KEY"] = "factice"

def setup(odds_remove, credits_left=400, extra_picks=()):
    if os.path.exists(W): shutil.rmtree(W)
    shutil.copytree(REPO + "/docs", W); U.ROOT = W
    for f in ("data.json", "picks.json"): shutil.copy(f"{REPO}/tests/fixtures/{f}", f"{W}/{f}")
    d = json.load(open(W + "/data.json"))
    for k in odds_remove: d["odds"].pop(k, None)
    d["credits"]["left"] = credits_left; STATE["left"] = credits_left
    json.dump(d, open(W + "/data.json", "w"))
    p = json.load(open(W + "/picks.json")) + list(extra_picks)
    json.dump(p, open(W + "/picks.json", "w"))
def run():
    CALLS.clear(); U.main(); return json.load(open(W + "/data.json")), json.load(open(W + "/picks.json"))

orig = json.load(open(REPO + "/tests/fixtures/picks.json"))
# 1. Cotes manquantes pour DET (22h, dans la fenêtre), BUF (23h), BOS (commencé), COL (01h : dans la fenêtre de 6h)
setup(["2026020578", "2026020579", "2026020576", "2026020584"],
      extra_picks=[{"id": "T1", "date": "2026-12-20", "game": 2026020576, "pid": 1, "player": "A. Test", "team": "BOS", "opp": "PHI",
                    "m": "g", "p": .3, "odds": None, "mkt": None, "res": None, "ts": "2026-12-20T18:05:00Z"},
                   {"id": "T2", "date": "2026-12-20", "game": 2026020576, "pid": 2, "player": "B. Test", "team": "BOS", "opp": "PHI",
                    "m": "g", "p": .3, "odds": None, "mkt": None, "res": None, "ts": "2026-12-20T17:00:00Z"}])
d, p = run(); print("passage 1 : appels payants", sorted(CALLS), "oddsTry", d["oddsTry"])
# veille : matchs d'hier (9), avec leur résultat lu dans la feuille de match
assert d["veille"]["date"] == "2026-12-19" and len(d["veille"]["games"]) == 9, d["veille"]["date"]
assert all(str(g["id"]) in d["res"] for g in d["veille"]["games"]), "résultats d'hier"
print("veille OK :", [(g["a"], g["sa"], g["h"], g["sh"]) for g in d["veille"]["games"]][:3])
assert sorted(CALLS) == ["evBUF", "evCOL", "evDET"], CALLS   # BOS commencé : jamais payé
d, p = run(); print("passage 2 : appels payants", sorted(CALLS), "oddsTry", d["oddsTry"])
assert len(CALLS) == 3
d, p = run(); print("passage 3 : appels payants", sorted(CALLS), "oddsTry", d["oddsTry"])
assert CALLS == [], "au-delà de 2 essais : plus d'appel"
# late
t = {x["id"]: x for x in p}
assert t["T1"].get("late") is True and "late" not in t["T2"], (t["T1"], t["T2"])
# pronos existants intacts (aucun champ modifié)
for x in orig: assert t[x["id"]] == x, x["id"]
nouveaux = [x for x in p if x["id"] not in {o["id"] for o in orig} and x["id"] not in ("T1", "T2")]
print("nouveaux pronos", len(nouveaux), "tous avec ts:", all("ts" in x for x in nouveaux), "late:", sum(bool(x.get("late")) for x in nouveaux))
started = {x["id"] for dd in D0["days"] for x in dd["games"] if x["st"] not in ("FUT", "PRE") or x["t"] <= "2026-12-20T19:30:00Z"}
assert not any(x["game"] in started for x in nouveaux)
# 2. Réserve de crédits
setup(["2026020578"], credits_left=10); d, p = run(); print("réserve 10 crédits : appels", CALLS); assert CALLS == []
# 3. Fenêtre de 6h : à 12h UTC, le match de 22h n'est pas encore cherché
NOW = datetime(2026, 12, 20, 12, 0, tzinfo=timezone.utc)
setup(["2026020578", "2026020584"]); d, p = run(); print("12h UTC : appels", CALLS); assert CALLS == []
print("OK")
# 4. Création de pronos : on retire de la copie ceux du match DET (22h) et on vérifie qu'ils reviennent, avec ts et sans late
NOW = datetime(2026, 12, 20, 19, 30, tzinfo=timezone.utc)
setup([]); pk = json.load(open(W + "/picks.json")); n0 = sum(x["game"] == 2026020578 for x in pk)
json.dump([x for x in pk if x["game"] != 2026020578], open(W + "/picks.json", "w"))
d, p = run(); re_ = [x for x in p if x["game"] == 2026020578]
print("pronos DET recréés", len(re_), "sur", n0, "ts", re_[0]["ts"] if re_ else None, "late", any(x.get("late") for x in re_))
assert len(re_) == n0 and all(x["ts"] == "2026-12-20T19:30:00Z" and not x.get("late") for x in re_)
print("OK création")

# 5. Filtre des absents : le joueur DET qui a le plus de pronos manque à la feuille du dernier match de DET → aucun prono pour lui,
#    les autres sont notés normalement ; les autres équipes (calendrier introuvable) ne sont pas filtrées.
cible = max({x["pid"] for x in re_ if x["team"] == "DET"}, key=lambda q: sum(x["pid"] == q for x in re_))
n_cible = sum(x["pid"] == cible for x in re_)
fg = U.get
def get_der(path):
    if path == "/club-schedule-season/DET/now":
        return {"games": [{"id": 1, "gameType": 2, "gameState": "OFF", "gameDate": "2026-12-18", "startTimeUTC": "2026-12-18T23:00:00Z"},
                          {"id": 2, "gameType": 2, "gameState": "FUT", "gameDate": "2026-12-20", "startTimeUTC": "2026-12-20T22:00:00Z"}]}
    if path == "/gamecenter/1/boxscore":
        joueurs = [{"playerId": q[9]} for q in D0["cs"]["DET"]["sk"] if q[9] != cible]
        return {"awayTeam": {"abbrev": "DET"}, "homeTeam": {"abbrev": "XXX"}, "playerByGameStats": {"awayTeam": {"forwards": joueurs, "defense": [], "goalies": []}}}
    return fg(path)
U.get = get_der
setup([]); pk = json.load(open(W + "/picks.json"))
json.dump([x for x in pk if x["game"] != 2026020578], open(W + "/picks.json", "w"))
d, p = run(); re2 = [x for x in p if x["game"] == 2026020578]
print("filtre absents : pronos DET", len(re2), "au lieu de", len(re_), "· joueur absent", cible, "der", {k: (v["id"], len(v["pl"])) for k, v in d["der"].items()})
assert len(re2) == len(re_) - n_cible and not any(x["pid"] == cible for x in re2)
assert list(d["der"]) == ["DET"] and d["der"]["DET"]["jour"] == "2026-12-20"
# relu depuis data.json le même jour : plus aucun appel au calendrier
appels = []
U.get = lambda path: (appels.append(path), get_der(path))[1]
shutil.copy(W + "/data.json", W + "/d.json"); d, p = run()
assert "/club-schedule-season/DET/now" not in appels and "/gamecenter/1/boxscore" not in appels, appels
# les pronos déjà enregistrés ne sont jamais retirés : on remet ceux du joueur et on relance
U.get = get_der
setup([]); d, p = run(); assert sum(x["pid"] == cible and x["game"] == 2026020578 for x in p) == n_cible
U.get = fg
print("OK absents")

# 6. Ligue (pages Classements et Leaders) : forme sur 10 matchs depuis les vrais calendriers enregistrés, leaders, relecture le même jour
def get_ligue(path):
    f = f"{REPO}/tests/fixtures/v1{path.split('?')[0]}.json"
    if path.startswith("/club-schedule-season/") or "-stats-leaders/" in path:
        return json.load(open(f))
    return fg(path)
U.get = get_ligue
setup([]); d, p = run(); L = d["ligue"]
cal = json.load(open(f"{REPO}/tests/fixtures/v1/club-schedule-season/TOR/now.json"))["games"]
fin = sorted((g for g in cal if g["gameType"] == 2 and g["gameState"] in ("OFF", "FINAL")), key=lambda g: g["startTimeUTC"])[-10:]
attendu = "".join("V" if (g["homeTeam"] if g["homeTeam"]["abbrev"] == "TOR" else g["awayTeam"])["score"] > (g["awayTeam"] if g["homeTeam"]["abbrev"] == "TOR" else g["homeTeam"])["score"]
                  else "P" if g["gameOutcome"]["lastPeriodType"] in ("OT", "SO") else "D" for g in fin)
print("forme TOR", L["forme"]["TOR"], "attendu", attendu, "· équipes", len(L["forme"]), "· leaders", {k: len(v) for k, v in L["leaders"].items()})
assert L["forme"]["TOR"] == attendu and len(attendu) == 10 and set("".join(L["forme"].values())) <= set("VDP")
assert set(L["leaders"]) == {"goals", "assists", "points", "wins", "savePctg", "goalsAgainstAverage"} and L["leaders"]["goals"][0][1] == "L. Draisaitl"
appels = []
U.get = lambda path: (appels.append(path), get_ligue(path))[1]
d, p = run()
assert not any("stats-leaders" in a for a in appels), "relu le même jour"
U.get = fg
print("OK ligue")

# 7. Mouvements d'effectif détectés (transactions.json) : relevé de départ, puis le lendemain transfert, arrivée, départ,
#    équipe illisible, réponse incomplète et réponse douteuse (trop de changements) ; relecture le même jour.
EQS = sorted(D0["teams"])
def roster_reel(ab):
    f = f"{REPO}/tests/fixtures/v1/roster/{ab}/current.json"
    if os.path.exists(f): return json.load(open(f))
    base = 9000000 + EQS.index(ab) * 100   # équipes sans réponse enregistrée : 22 joueurs fictifs
    return {"forwards": [{"id": base + i, "firstName": {"default": "Fictif"}, "lastName": {"default": f"{ab}{i}"}, "positionCode": "C", "sweaterNumber": i} for i in range(22)], "defensemen": [], "goalies": []}
R1 = {ab: roster_reel(ab) for ab in EQS}
appels = []
def get_ro(R):
    def g(path):
        appels.append(path); ab = path.split("/")[2]
        if R[ab] is None: raise OSError("panne simulée")
        return R[ab]
    return g
U.get = get_ro(R1)
t1 = U.effectifs(EQS, "2026-12-20", {})
assert len(t1["effectifs"]) == 32 and t1["mouvements"] == [] and t1["jour"] == "2026-12-20", "relevé de départ sans mouvement"
assert t1["debut"] == "2026-12-20"
assert U.effectifs(EQS, "2026-12-20", t1) is None, "déjà fait aujourd'hui"
import copy
R2 = copy.deepcopy(R1)
transfere = R2["TOR"]["forwards"].pop(0); R2["DET"]["forwards"].append(transfere)          # TOR → DET
parti = R2["WSH"]["defensemen"].pop(0)                                                     # quitte WSH
R2["STL"]["forwards"].append({"id": 8999999, "firstName": {"default": "Nouveau"}, "lastName": {"default": "Venu"}, "positionCode": "L", "sweaterNumber": 99})
R2["FLA"] = {"forwards": R2["FLA"]["forwards"][:5], "defensemen": [], "goalies": []}       # incomplète : ignorée
R2["TBL"] = None                                                                             # illisible : ancien relevé gardé
R2["BOS"]["forwards"] = [dict(p, id=p["id"] + 50) for p in R2["BOS"]["forwards"][:10]] + R2["BOS"]["forwards"][10:]  # 20 changements : douteux
U.get = get_ro(R2)
t2 = U.effectifs(EQS, "2026-12-21", t1)
M = {m["pid"]: m for m in t2["mouvements"]}
print("mouvements détectés", [(m["type"], m["nom"], m["de"], m["vers"]) for m in t2["mouvements"]])
assert set(M) == {transfere["id"], parti["id"], 8999999}, M
assert M[transfere["id"]]["type"] == "transfert" and M[transfere["id"]]["de"] == "TOR" and M[transfere["id"]]["vers"] == "DET"
assert M[parti["id"]]["type"] == "depart" and M[parti["id"]]["de"] == "WSH" and M[parti["id"]]["vers"] is None
assert M[8999999] == {"d": "2026-12-21", "pid": 8999999, "nom": "N. Venu", "pos": "L", "de": None, "vers": "STL", "type": "arrivee"}
assert t2["effectifs"]["TBL"] == t1["effectifs"]["TBL"] and t2["effectifs"]["FLA"] == t1["effectifs"]["FLA"]
assert t2["jour"] == "2026-12-21", "30 équipes lues sur 32 : jour fait"
assert t2["debut"] == "2026-12-20"
# 3 équipes illisibles : jour pas marqué fait, nouvel essai au passage suivant, sans compter deux fois les mouvements
R3 = copy.deepcopy(R2); R3["UTA"] = R3["VGK"] = R3["WPG"] = None; R3["FLA"] = R1["FLA"]; R3["TBL"] = R1["TBL"]
U.get = get_ro(R3); t2b = U.effectifs(EQS, "2026-12-21", t1)
assert t2b["jour"] == "2026-12-20" and len(t2b["mouvements"]) == 2, "arrêt après 3 pannes : WSH (dernière) pas lue"
U.get = get_ro(R2); t2c = U.effectifs(EQS, "2026-12-21", t2b)
assert t2c["jour"] == "2026-12-21" and len(t2c["mouvements"]) == 3, t2c["mouvements"]
# 3 pannes de suite : on arrête de demander (le robot a 10 min en tout)
appels.clear(); U.get = get_ro({ab: None for ab in EQS}); t3 = U.effectifs(EQS, "2026-12-22", t2)
assert len(appels) == 3 and t3 is None, "rien lu : fichier gardé tel quel"
# mouvements de plus de 60 jours oubliés
U.get = get_ro(R2); assert U.effectifs(EQS, "2027-03-01", t2)["mouvements"] == []
# dans le robot complet : transactions.json écrit, pronos et data.json intacts même si les effectifs sont en panne
U.get = fg
setup([]);
if os.path.exists(W + "/transactions.json"): os.remove(W + "/transactions.json")
d, p = run()
assert len(p) >= len(orig) and d["teams"], "panne des effectifs sans effet sur le reste"
assert not os.path.exists(W + "/transactions.json") or json.load(open(W + "/transactions.json"))["mouvements"] == []
print("OK effectifs")

# 8. Archive des matchs terminés (Lot 5a) : probas figées + cotes + résultat, par mois, jamais effacée
setup([])
Dx = json.load(open(W + "/data.json")); Dx["res"] = {}; json.dump(Dx, open(W + "/data.json", "w"))  # résultats relus dans les feuilles de match (avec les noms)
def get_box(path):  # vraie feuille de match enregistrée quand elle existe (noms des joueurs)
    f = f"{REPO}/tests/fixtures/v1{path}.json"
    return json.load(open(f)) if "/boxscore" in path and os.path.exists(f) else fake_get(path)
U.get = get_box
d, p = run()
U.get = fake_get
A = {}
for f in sorted(os.listdir(W + "/archives")): A.update(json.load(open(f"{W}/archives/{f}")))
fin = [k for k in d["res"] if d["pre"].get(k) or d["odds"].get(k)]
assert fin and set(fin) <= set(A), ("archive incomplète", fin, list(A))
k = fin[0]
assert A[k]["pre"] == d["pre"].get(k, {}) and A[k]["odds"] == d["odds"].get(k, {}) and A[k]["pl"] == d["res"][k]["pl"] and A[k]["s"] == d["res"][k]["s"]
assert all(set(v) == {"d", "t", "a", "h", "s", "pre", "odds", "pl", "n"} for v in A.values())
print("noms archivés", len(A[k]["n"]), list(A[k]["n"].items())[:2])
assert len(A[k]["n"]) >= 30 and all(len(v) == 2 and v[0] and v[1] in (A[k]["a"], A[k]["h"]) for v in A[k]["n"].values()), "noms des joueurs"
# un match plus vieux, déjà archivé, n'est jamais effacé ; un 2e passage ne change rien
f0 = sorted(os.listdir(W + "/archives"))[0]
X = json.load(open(f"{W}/archives/{f0}")); X["2026020001"] = {"d": f0[:7] + "-01", "t": f0[:7] + "-01T23:00:00Z", "a": "TOR", "h": "MTL", "s": [1, 2], "pre": {}, "odds": {}, "pl": {}, "n": {}}
json.dump(X, open(f"{W}/archives/{f0}", "w"))
avant = open(f"{W}/archives/{f0}").read()
d, p = run()
assert "2026020001" in json.load(open(f"{W}/archives/{f0}")), "vieux match effacé"
assert json.load(open(f"{W}/archives/{f0}")) == json.loads(avant), "2e passage a changé l'archive"
print("archive :", {f: len(json.load(open(f"{W}/archives/{f}"))) for f in os.listdir(W + "/archives")}, "· match", k, len(A[k]["pre"]), "probas", len(A[k]["odds"]), "cotes")
print("OK archive")
