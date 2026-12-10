"""PCE 92 – M5 – Enregistrer puis analyser un profil de courant (INA219).

Sert à mesurer ce que coûte VRAIMENT un réveil du nœud (mesure seule, ou mesure + trame),
avec le vrai programme de l'émulateur : durée de l'éveil, courant, charge en mAh.

1. Enregistrer (nœud sur batterie, INA219 en série, carte enregistreuse branchée au PC) :
       python profil.py enregistrer --ina COM6 --sortie releves/profil_SF7_1.csv
   Ctrl+C pour arrêter. Nécessite : pip install pyserial

2. Analyser :
       python profil.py analyser releves/profil_SF7_1.csv --sf 7
   Découpe l'enregistrement en réveils (courant au-dessus de --seuil-eveil) et classe chacun :
   « trame » si le courant dépasse --seuil-emission (la radio a émis), sinon « mesure ».
   Donne, pour chaque type : nombre, durée moyenne, charge moyenne en mA·s et en mAh,
   à comparer au L1 (une mesure : 0,0136 mAh ; une trame : 0,0655 / 0,0879 / 0,1563 mAh
   en SF7 / SF10 / SF12).
   Le sommeil (quelques µA) est sous la résolution de l'INA219 : il se mesure au multimètre.
"""
import argparse
import csv
import sys
import time
from pathlib import Path

L1_MAH = {"mesure": 0.0136, "trame SF7": 0.0655, "trame SF10": 0.0879, "trame SF12": 0.1563}


def enregistrer(port, sortie):
    import serial  # pip install pyserial

    ina = serial.Serial(port, 921600, timeout=0.1)
    Path(sortie).parent.mkdir(parents=True, exist_ok=True)
    n = 0
    with open(sortie, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["t_s", "courant_mA"])
        t0 = time.perf_counter()
        try:
            while True:
                mots = ina.readline().decode("ascii", "replace").split()
                if len(mots) != 3 or mots[0] != "I":
                    continue
                try:
                    courant = float(mots[2])
                except ValueError:
                    continue
                w.writerow([f"{time.perf_counter() - t0:.4f}", f"{courant:.2f}"])
                n += 1
                if n % 5000 == 0:
                    f.flush()   # rien de perdu si le programme est coupé brutalement
                    print(f"  {n} mesures, {courant:.1f} mA")
        except KeyboardInterrupt:
            pass
    print(f"{n} mesures enregistrées dans {sortie}")


def lire(fichier):
    with open(fichier, encoding="utf-8") as f:
        return [(float(l["t_s"]), float(l["courant_mA"])) for l in csv.DictReader(f)]


def decouper(lignes, seuil_eveil, seuil_emission, pause_max_s=0.5):
    """Réveils = passages au-dessus de seuil_eveil, fusionnés s'ils sont séparés de moins de
    pause_max_s (une trame comprend l'émission puis l'attente des fenêtres de réception)."""
    reveils, courant = [], None
    for k in range(len(lignes) - 1):
        t, i = lignes[k]
        dt = lignes[k + 1][0] - t
        if i < seuil_eveil:
            continue
        if courant is None or t - courant["fin"] > pause_max_s:
            courant = {"debut": t, "fin": t, "charge": 0.0, "max": 0.0}
            reveils.append(courant)
        courant["fin"] = t + dt
        courant["charge"] += i * dt
        courant["max"] = max(courant["max"], i)
    for r in reveils:
        r["duree"] = r["fin"] - r["debut"]
        r["type"] = "trame" if r["max"] >= seuil_emission else "mesure"
    return reveils


def afficher(reveils, sf):
    print("| n° | Début (s) | Type | Durée (s) | Courant max (mA) | Charge (mA·s) |")
    print("|---|---|---|---|---|---|")
    for n, r in enumerate(reveils, 1):
        print(f"| {n} | {r['debut']:.2f} | {r['type']} | {r['duree']:.3f} | {r['max']:.0f} | {r['charge']:.1f} |")
    print()
    print("| Type | Nombre | Durée moyenne (s) | Charge moyenne (mA·s) | Charge (mAh) | L1 (mAh) | Écart |")
    print("|---|---|---|---|---|---|---|")
    for t in ("mesure", "trame"):
        rs = [r for r in reveils if r["type"] == t]
        if not rs:
            continue
        duree = sum(r["duree"] for r in rs) / len(rs)
        charge = sum(r["charge"] for r in rs) / len(rs)
        ref = L1_MAH["mesure"] if t == "mesure" else L1_MAH.get(f"trame SF{sf}")
        ecart = f"{(charge / 3600 - ref) / ref * 100:+.0f} %" if ref else "—"
        print(f"| {t} | {len(rs)} | {duree:.3f} | {charge:.1f} | {charge / 3600:.4f} | "
              f"{ref if ref else '— (préciser --sf)'} | {ecart} |")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")   # accents et « · » corrects sous Windows, même redirigés
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sp = p.add_subparsers(dest="action", required=True)
    e = sp.add_parser("enregistrer")
    e.add_argument("--ina", required=True, help="port série de la carte INA219 (ex. COM6)")
    e.add_argument("--sortie", required=True, help="fichier CSV à écrire")
    a = sp.add_parser("analyser")
    a.add_argument("fichier")
    a.add_argument("--sf", type=int, choices=(7, 10, 12), help="SF utilisé pendant l'enregistrement (pour comparer au L1)")
    a.add_argument("--seuil-eveil", type=float, default=15.0, help="courant (mA) au-dessus duquel le nœud est éveillé")
    a.add_argument("--seuil-emission", type=float, default=120.0, help="courant (mA) au-dessus duquel la radio émet")
    args = p.parse_args()
    if args.action == "enregistrer":
        enregistrer(args.ina, args.sortie)
    else:
        afficher(decouper(lire(args.fichier), args.seuil_eveil, args.seuil_emission), args.sf)
