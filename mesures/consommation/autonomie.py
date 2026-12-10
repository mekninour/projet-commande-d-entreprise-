"""PCE 92 – M5 – Autonomie du nœud : modèle du Livrable 1 avec les valeurs mesurées.

Lancer depuis ce dossier :
    python autonomie.py              # tableau comparatif L1 / mesuré (Markdown)
    python autonomie.py --verifier   # vérifie que le modèle redonne les chiffres du L1

Lit releves.csv : pour chaque paramètre, la valeur du L1 et la valeur mesurée (colonne
vide = pas encore mesuré : on garde la valeur du L1, signalée par « (L1) »).

Modèle (L1, annexe B, § 3), en mAh :
    mesure  = duree_mesure × (i_eveil + i_capteur) / 3600
    trame   = (ToA × i_emission + (duree_avant_emission + duree_attente_rx1) × i_eveil
               + duree_ecoute_rx × i_reception) / 3600
    jour    = N_mesures × mesure + N_trames × trame + i_sommeil × 24 + autodecharge
    autonomie (jours) = batterie_utilisable / jour
Le L1 compte l'éveil et la réception au même courant (90 mA) ; ici on les sépare, puisqu'on
les mesure séparément. Avec les valeurs du L1, le résultat est identique.
Si la charge d'une mesure ou d'une trame a été mesurée directement à l'INA219 (lignes
charge_* de releves.csv, en mA·s, données par profil.py), elle remplace ce calcul.
"""
import argparse
import csv
import math
import sys
from pathlib import Path

DOSSIER = Path(__file__).resolve().parent

# Trames et mesures par jour, d'après le L1 (annexe B, § 4 et 5).
SCENARIOS = [
    ("Contrat : 1 mesure et 1 trame / 30 min", 48, 48),
    ("S0b naïf : 1 mesure et 1 trame / 5 min", 288, 288),
    ("S4, jour calme", 96, 26),
    ("S4, jour de crue", 160, 52),
]
SFS = (7, 10, 12)
OCTETS_LORAWAN = 12 + 13   # charge utile + en-tête LoRaWAN, comme dans le L1


def temps_antenne(sf, octets=OCTETS_LORAWAN, bw=125e3, cr=1, preambule=8):
    """Temps d'antenne LoRa (s), formule Semtech, en-tête explicite, CRC, LDRO en SF11-12."""
    de = 1 if sf >= 11 else 0
    ts = 2 ** sf / bw
    n = 8 + max(math.ceil((8 * octets - 4 * sf + 28 + 16) / (4 * (sf - 2 * de))) * (cr + 4), 0)
    return (preambule + 4.25) * ts + n * ts


def lire_releves(chemin=DOSSIER / "releves.csv"):
    """-> {parametre: (valeur_L1, valeur_mesuree ou None)}"""
    valeurs = {}
    with open(chemin, encoding="utf-8") as f:
        for ligne in csv.DictReader(f):
            mesure = ligne["valeur_mesuree"].strip()
            valeurs[ligne["parametre"]] = (float(ligne["valeur_L1"]), float(mesure) if mesure else None)
    return valeurs


CHARGES_DIRECTES = ("charge_mesure", "charge_trame_sf7", "charge_trame_sf10", "charge_trame_sf12")


def choisir(releves, source):
    """source = "L1" ou "mesure" (valeur mesurée si elle existe, sinon celle du L1)."""
    return {k: (l1 if source == "L1" or m is None else m) for k, (l1, m) in releves.items()}


def directes(releves):
    """Charges mesurées à l'INA219, seulement celles qui ont été mesurées."""
    return {k: releves[k][1] for k in CHARGES_DIRECTES if k in releves and releves[k][1] is not None}


def couts(p, sf, mesures_directes=None):
    """Coût d'une mesure et d'une trame (mAh), et charge fixe par jour.
    mesures_directes : charges mesurées à l'INA219 (charge_mesure, charge_trame_sfX, en mA·s) ;
    quand elles existent, elles remplacent le calcul à partir des courants et des durées."""
    d = mesures_directes or {}
    if d.get("charge_mesure") is not None:
        mesure = d["charge_mesure"] / 3600
    else:
        mesure = p["duree_mesure"] * (p["i_eveil"] + p["i_capteur"]) / 3600
    if d.get(f"charge_trame_sf{sf}") is not None:
        trame = d[f"charge_trame_sf{sf}"] / 3600
    else:
        trame = (temps_antenne(sf) * p["i_emission"]
                 + (p["duree_avant_emission"] + p["duree_attente_rx1"]) * p["i_eveil"]
                 + p["duree_ecoute_rx"] * p["i_reception"]) / 3600
    fixe = p["i_sommeil"] * 24 + p["autodecharge"]
    return mesure, trame, fixe


def par_jour(p, sf, n_mesures, n_trames, mesures_directes=None):
    mesure, trame, fixe = couts(p, sf, mesures_directes)
    return n_mesures * mesure + n_trames * trame + fixe


def verifier():
    """Le modèle doit redonner les chiffres publiés dans le L1 (annexe B, § 3 et 4)."""
    p = choisir(lire_releves(), "L1")
    attendus = [
        ("coût d'une mesure", couts(p, 7)[0], 0.0136, 0.0001),
        ("coût d'une trame SF7", couts(p, 7)[1], 0.0655, 0.0001),
        ("coût d'une trame SF10", couts(p, 10)[1], 0.0879, 0.0001),
        ("coût d'une trame SF12", couts(p, 12)[1], 0.1563, 0.0001),
        ("charge fixe par jour", couts(p, 7)[2], 7.15, 0.01),
        ("contrat SF7, mAh par jour", par_jour(p, 7, 48, 48), 10.95, 0.01),
        ("contrat SF12, mAh par jour", par_jour(p, 12, 48, 48), 15.31, 0.01),
        ("contrat SF12, autonomie (jours)", p["batterie_utilisable"] / par_jour(p, 12, 48, 48), 314, 0.5),
    ]
    echecs = 0
    for nom, obtenu, attendu, tolerance in attendus:
        ok = abs(obtenu - attendu) <= tolerance
        echecs += not ok
        print(f"  {'OK   ' if ok else 'ÉCHEC'}  {nom} : {obtenu:.4f} (L1 : {attendu})")
    print(f"\n{len(attendus) - echecs} réussi(s), {echecs} échec(s)")
    return echecs == 0


def tableau():
    releves = lire_releves()
    l1, mes, dm = choisir(releves, "L1"), choisir(releves, "mesure"), directes(releves)
    manquants = [k for k, (_, m) in releves.items() if m is None and k not in CHARGES_DIRECTES]

    print("## Paramètres\n")
    print("| Paramètre | L1 | Mesuré | Écart |")
    print("|---|---|---|---|")
    for k, (v1, vm) in releves.items():
        ecart = f"{(vm - v1) / v1 * 100:+.0f} %" if vm is not None and v1 else "—"
        print(f"| {k} | {v1:g} | {'—' if vm is None else f'{vm:g}'} | {ecart} |")

    print("\n## Coût unitaire (mAh)\n")
    print("| | L1 | Mesuré |")
    print("|---|---|---|")
    print(f"| Une mesure | {couts(l1, 7)[0]:.4f} | {couts(mes, 7, dm)[0]:.4f} |")
    for sf in SFS:
        print(f"| Une trame SF{sf} (temps d'antenne {temps_antenne(sf):.3f} s) "
              f"| {couts(l1, sf)[1]:.4f} | {couts(mes, sf, dm)[1]:.4f} |")
    print(f"| Charge fixe par jour (sommeil + autodécharge) | {couts(l1, 7)[2]:.2f} | {couts(mes, 7)[2]:.2f} |")

    print("\n## Autonomie sans recharge (jours)\n")
    print("| Scénario | " + " | ".join(f"SF{sf} L1 | SF{sf} mesuré" for sf in SFS) + " |")
    print("|---|" + "---|---|" * len(SFS))
    for nom, nm, nt in SCENARIOS:
        cases = []
        for sf in SFS:
            a1 = l1["batterie_utilisable"] / par_jour(l1, sf, nm, nt)
            am = mes["batterie_utilisable"] / par_jour(mes, sf, nm, nt, dm)
            cases += [f"{a1:.0f}", f"{am:.0f}"]
        print(f"| {nom} | " + " | ".join(cases) + " |")

    if manquants:
        print(f"\nPas encore mesuré (valeur du L1 gardée) : {', '.join(manquants)}.")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")   # accents et « · » corrects sous Windows, même redirigés
    a = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    a.add_argument("--verifier", action="store_true", help="vérifie le modèle sur les chiffres du L1")
    args = a.parse_args()
    if args.verifier:
        sys.exit(0 if verifier() else 1)
    tableau()
