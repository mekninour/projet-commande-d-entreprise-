"""PCE 92 – Test sans matériel : R3, tampon côté nœud pendant une coupure radio (banc PC).

Pour chaque crue, la radio est coupée 5 h 30 à partir du franchissement du seuil (ou du
milieu du scénario s'il n'y en a pas) ; le nœud garde ses mesures et les renvoie au retour
de la radio. Vérifié pour les modes fixe 30 min et S4 (L1) : toutes les mesures mises en
tampon sont renvoyées (rattrapées = ajoutées), aucune n'est écrasée, le tampon finit vide.

Lancer depuis la racine du dépôt, après `make -C emulateur` :
    python3 tests/sans_materiel/test_r3_coupure_radio.py
"""
import csv
import re
import subprocess
import sys
from pathlib import Path

RACINE = Path(__file__).resolve().parents[2]
BANC = RACINE / "emulateur" / "banc_r3"
DUREE = 5 * 3600 + 1800
if not BANC.exists():
    print("Compiler d'abord le banc : make -C emulateur")
    sys.exit(1)

ok = ko = 0
for scen in sorted((RACINE / "donnees" / "scenarios").glob("scenario_[01][0-9]_*.csv")):
    if scen.name.startswith("scenario_00"):
        continue
    with open(scen, encoding="utf-8") as fh:
        pts = [(int(l[0]), int(l[2])) for l in list(csv.reader(fh, delimiter=";"))[1:]]
    valides = [h for _, h in pts if h != 65535]
    base, debut = None, None
    for t, h in pts:
        if h == 65535:
            continue
        base = h if base is None else min(base, h)
        if h >= base + 500 and h - base < 1500:
            debut = t
            break
    if debut is None:
        debut = pts[len(pts) // 2][0]
    for mode in ("fixe", "s4"):
        r = subprocess.run([str(BANC), str(scen), mode, "--r3-coupure", f"{debut}:{debut + DUREE}"],
                           capture_output=True, text=True)
        m = re.search(r"ajoutes=(\d+) rattrapes=(\d+) ecrases=(\d+) restants=(\d+)", r.stderr)
        if not m:
            ko += 1
            print(f"  ÉCHEC  {scen.name[:11]} {mode} : pas de bilan R3 ({r.stderr.strip()[:80]})")
            continue
        a, rt, e, rest = map(int, m.groups())
        bon = a > 0 and a == rt and e == 0 and rest == 0
        ok += bon
        ko += not bon
        print(f"  {'OK   ' if bon else 'ÉCHEC'}  {scen.name[:11]} {mode:<4} coupure t+{debut / 3600:.1f} h : "
              f"{a} mesure(s) en tampon, {rt} renvoyée(s), {e} écrasée(s), {rest} restante(s)")
print(f"\n{ok} réussi(s), {ko} échec(s)")
sys.exit(1 if ko else 0)
