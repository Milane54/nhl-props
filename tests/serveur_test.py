"""Faux relais pour tester les pages sans réseau : sert tests/fixtures/v1/… comme le ferait le proxy Cloudflare.
Usage : python3 tests/serveur_test.py [port] [--direct] [--panne]
  --direct : simule deux matchs en cours le 2026-12-20 (TBL-DET en 2e période, DAL-WPG à l'entracte)
  --panne  : répond 502 à tout (pour tester le mode secours)
  --reel   : sert d'abord tests/fixtures/live/ (vrais matchs en cours capturés le 20/12/2026), sinon tests/fixtures/
Puis ouvrir http://localhost:8000/index.html?proxy=http://localhost:8766 (site servi par python3 -m http.server -d docs 8000)."""
import json, os, sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

FX = os.path.join(os.path.dirname(__file__), "fixtures")
PORT = int(next((a for a in sys.argv[1:] if a.isdigit()), 8766))
DIRECT, PANNE, REEL = "--direct" in sys.argv, "--panne" in sys.argv, "--reel" in sys.argv
LIVE = os.path.join(os.path.dirname(__file__), "fixtures", "live")


def simuler_direct(d):
    for g in d.get("games", []):
        if g["id"] == 2026020578:
            g.update(gameState="LIVE", period=2, periodDescriptor={"number": 2, "periodType": "REG", "maxRegulationPeriods": 3},
                     clock={"timeRemaining": "12:41", "secondsRemaining": 761, "running": True, "inIntermission": False})
            g["awayTeam"].update(score=1, sog=14); g["homeTeam"].update(score=1, sog=9)
            g["goals"] = [
                {"period": 1, "periodDescriptor": {"number": 1, "periodType": "REG"}, "timeInPeriod": "08:12", "name": {"default": "N. Kucherov"},
                 "teamAbbrev": "TBL", "goalsToDate": 15, "strength": "pp", "goalModifier": "none", "assists": []},
                {"period": 2, "periodDescriptor": {"number": 2, "periodType": "REG"}, "timeInPeriod": "03:05", "name": {"default": "A. DeBrincat"},
                 "teamAbbrev": "DET", "goalsToDate": 18, "strength": "ev", "goalModifier": "none", "assists": []}]
        if g["id"] == 2026020580:
            g.update(gameState="CRIT", period=1, periodDescriptor={"number": 1, "periodType": "REG", "maxRegulationPeriods": 3},
                     clock={"timeRemaining": "00:00", "secondsRemaining": 0, "running": False, "inIntermission": True})
            g["awayTeam"].update(score=0, sog=7); g["homeTeam"].update(score=0, sog=11)
    return d


class H(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def do_GET(self):
        rel = self.path.split("?")[0].lstrip("/") + ".json"
        chemin = os.path.normpath(os.path.join(FX, rel))
        if REEL and os.path.exists(os.path.join(LIVE, rel)):
            chemin = os.path.normpath(os.path.join(LIVE, rel))
        if PANNE or not chemin.startswith(FX) or not os.path.exists(chemin):
            self.send_response(502 if PANNE else 404); self.send_header("Access-Control-Allow-Origin", "*"); self.end_headers(); return
        d = json.load(open(chemin, encoding="utf-8"))
        if DIRECT and self.path.startswith("/v1/score/2026-12-20"):
            d = simuler_direct(d)
        corps = json.dumps(d).encode()
        self.send_response(200); self.send_header("Content-Type", "application/json"); self.send_header("Access-Control-Allow-Origin", "*")
        self.end_headers(); self.wfile.write(corps)


ThreadingHTTPServer(("127.0.0.1", PORT), H).serve_forever()
