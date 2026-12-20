"""Vérifications de la charte graphique (à lancer avant chaque commit qui touche au site) :
1. Contraste : chaque couleur de texte fait au moins 4,5:1 sur --card, en clair ET en sombre.
2. Aucune couleur écrite en dur hors de docs/css/theme.css et docs/js/equipes.js
   (codes #rgb/#rrggbb, rgb(), hsl() dans le HTML et le JS ; Chart.js dans docs/js/vendor est ignoré).
Usage : python3 scripts/verif_charte.py   (code de sortie 1 si un problème est trouvé)"""
import os, re, sys

DOCS = os.path.join(os.path.dirname(__file__), "..", "docs")
TEXTE = ["ink", "mute", "blue", "red", "live", "good", "bad", "warn", "neutral", "model", "market"]
AUTORISES = {os.path.normpath(os.path.join(DOCS, f)) for f in ("css/theme.css", "js/equipes.js")}


def lum(h):
    v = [int(h[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    v = [x / 12.92 if x <= .03928 else ((x + .055) / 1.055) ** 2.4 for x in v]
    return .2126 * v[0] + .7152 * v[1] + .0722 * v[2]


def contraste(a, b):
    x, y = sorted((lum(a), lum(b)), reverse=True)
    return (x + .05) / (y + .05)


def hex6(h):
    return "#" + "".join(c * 2 for c in h[1:]) if len(h) == 4 else h


css = open(os.path.join(DOCS, "css/theme.css"), encoding="utf-8").read()
var = {m[0]: (hex6(m[1]), hex6(m[2])) for m in re.findall(r"--([\w-]+):\s*light-dark\((#\w+),\s*(#\w+)\)", css)}
ok = True
print("Contraste sur --card (minimum 4,5:1)   clair   sombre")
for n in TEXTE:
    c = [contraste(var[n][i], var["card"][i]) for i in (0, 1)]
    bon = min(c) >= 4.5
    ok &= bon
    print(f"  --{n:<8} {c[0]:6.2f}  {c[1]:6.2f}  {'✓' if bon else '✗ TROP FAIBLE'}")

print("\nCouleurs écrites en dur hors de theme.css et equipes.js :")
motif = re.compile(r"#[0-9a-fA-F]{3}(?:[0-9a-fA-F]{3})?\b|\brgba?\(\s*\d|\bhsla?\(\s*\d")
trouve = 0
for racine, dossiers, fichiers in os.walk(DOCS):
    dossiers[:] = [d for d in dossiers if d != "vendor"]
    for f in fichiers:
        chemin = os.path.normpath(os.path.join(racine, f))
        if not f.endswith((".html", ".js", ".css")) or chemin in AUTORISES:
            continue
        for i, ligne in enumerate(open(chemin, encoding="utf-8"), 1):
            for m in motif.finditer(ligne):
                # ignore les ancres de liens (href="#…") et les sélecteurs d'id CSS/JS (#mkt, #tbl…)
                avant = ligne[:m.start()]
                if m.group().startswith("#") and (avant.endswith('href="') or not re.fullmatch(r"#[0-9a-fA-F]+", m.group())):
                    continue
                if m.group().startswith("#") and re.search(r"[\w-]", ligne[m.end():m.end() + 1] or " "):
                    continue
                trouve += 1
                print(f"  {os.path.relpath(chemin, DOCS)}:{i}: {m.group()}")
print("  aucune ✓" if not trouve else f"  {trouve} trouvée(s) ✗")
sys.exit(0 if ok and not trouve else 1)
