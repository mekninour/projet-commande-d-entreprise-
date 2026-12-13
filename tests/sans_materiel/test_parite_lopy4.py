"""PCE 92 – Test sans matériel : le code de la carte LoPy4 donne les mêmes résultats que le banc PC.

emulateur/essai_m2_materiel/firmware/modes_m2.py (MicroPython, portage de src/modes.cpp) est
exécuté sous CPython sur les 11 crues, dans les 2 réglages et les 4 modes, puis comparé aux
88 lignes de la campagne M2 du banc PC (emulateur/resultats/m2_*.csv) : trames, retard
d'alerte et nombre de mesures doivent être identiques.

Lancer depuis la racine du dépôt : python3 tests/sans_materiel/test_parite_lopy4.py
"""
import csv
import sys
from pathlib import Path

RACINE = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RACINE / "emulateur" / "essai_m2_materiel" / "firmware"))
import modes_m2 as M  # noqa: E402

ok = ko = 0
for f in sorted((RACINE / "emulateur" / "resultats").glob("m2_*.csv")):
    num, reglage = f.stem[3:5], f.stem[6:]
    scen = next((RACINE / "donnees" / "scenarios").glob(f"scenario_{num}_*.csv"))
    with open(scen, encoding="utf-8") as fh:
        points = [(int(l[0]), int(l[2])) for l in list(csv.reader(fh, delimiter=";"))[1:]]
    with open(f, encoding="utf-8") as fh:
        for l in csv.DictReader(fh):
            trames, retard, mesures, _ = M.rejouer(points, l["mode"], reglage)
            attendu = (int(l["trames"]), int(l["retard_alerte_s"]) if l["retard_alerte_s"] else None, int(l["mesures"]))
            obtenu = (trames, retard, mesures)
            bon = attendu == obtenu
            ok += bon
            ko += not bon
            if not bon:
                print(f"  ÉCHEC  {f.name} {l['mode']} : banc PC {attendu}, LoPy4 {obtenu}")
print(f"  {'OK   ' if not ko else 'ÉCHEC'}  modes_m2.py (LoPy4) contre le banc PC : {ok} ligne(s) identique(s) sur {ok + ko}")
print(f"\n{ok} réussi(s), {ko} échec(s)")
sys.exit(1 if ko else 0)
