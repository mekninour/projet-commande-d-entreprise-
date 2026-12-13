"""PCE 92 – Test sans matériel : le moteur d'alerte du Pi sur les 11 crues réelles.

Chaque crue est rejouée dans les 4 modes du nœud (code de la carte LoPy4, modes_m2.py) ; les
trames émises sont données au moteur d'alerte (plateforme/config/moteur_alerte.py), comme le
ferait S2, avec le seuil de démonstration du site (seuils.csv, node_id 101 à 111) et les
réglages de parametres_alerte.json. Aucun broker MQTT : les publications sont interceptées.

Vérifié :
  - chaque crue qui franchit le seuil déclenche une alerte du moteur, dans tous les modes ;
  - retard de l'alerte du moteur ≤ une période d'émission du mode (sinon : échec) ;
  - le cours d'eau calme (07) et le capteur défaillant (11, pics isolés à 4,5 m) : aucune alerte ;
  - pas de clignotement : au plus 3 entrées en alerte par crue.

Lancer depuis la racine du dépôt : python3 tests/sans_materiel/test_alertes_11_crues.py
Option --csv FICHIER : écrit le détail (une ligne par crue et par mode).
"""
import csv
import io
import json
import os
import sys
import types
from contextlib import redirect_stdout
from datetime import datetime, timedelta, timezone
from pathlib import Path

RACINE = Path(__file__).resolve().parents[2]
os.chdir(RACINE)   # le moteur lit plateforme/config/... en chemin relatif
if "paho" not in sys.modules:   # le moteur importe paho-mqtt ; inutile ici
    paho = types.ModuleType("paho"); paho.mqtt = types.ModuleType("paho.mqtt")
    paho.mqtt.client = types.ModuleType("paho.mqtt.client")
    sys.modules.update({"paho": paho, "paho.mqtt": paho.mqtt, "paho.mqtt.client": paho.mqtt.client})
sys.path.insert(0, str(RACINE / "plateforme" / "config"))
sys.path.insert(0, str(RACINE / "emulateur" / "essai_m2_materiel" / "firmware"))
import moteur_alerte as moteur  # noqa: E402
import modes_m2 as M  # noqa: E402

MODES = [("naif", "defaut", 5), ("fixe", "defaut", 30), ("s4", "defaut", 60), ("s4v1", "s4-regle", 120)]
NOMS = {"naif": "naïf", "fixe": "fixe 30 min", "s4": "S4 (L1)", "s4v1": "S4 réglé"}


class Client:
    def __init__(self):
        self.publies = []

    def publish(self, topic, payload, qos=0, retain=False):
        self.publies.append(json.loads(payload))


class Msg:
    def __init__(self, d):
        self.payload = json.dumps(d).encode("utf-8")


def rejouer(num, mode, reglage):
    scen = next((RACINE / "donnees" / "scenarios").glob(f"scenario_{num}_*.csv"))
    with open(scen, encoding="utf-8") as fh:
        lignes = list(csv.reader(fh, delimiter=";"))[1:]
    debut = datetime.fromisoformat(lignes[0][1].replace("Z", "+00:00"))
    points = [(int(l[0]), int(l[2])) for l in lignes]
    trames = []
    seq = [0]

    def emettre(t, h, alerte, next_min):
        seq[0] += 1
        trames.append((t, h, alerte, next_min, seq[0]))
    _, _, _, t_franchi = M.rejouer(points, mode, reglage, emettre)

    node = 100 + int(num)
    moteur.suivi_capteurs.clear()
    moteur.derniers_etats.clear()
    client = Client()
    with redirect_stdout(io.StringIO()):
        for t, h, alerte, next_min, s in trames:
            quand = debut + timedelta(seconds=t)
            moteur.maintenant = lambda q=quand: q
            moteur.on_message(client, None, Msg({
                "node_id": node, "seq": s, "water_mm": None if h == M.INVALIDE else h,
                "water_valid": h != M.INVALIDE, "alert": alerte, "next_min": next_min,
                "received_at": quand.strftime("%Y-%m-%dT%H:%M:%S.000Z")}))
    etats = [(o["received_at"], o["etat"], o["cause"]) for o in client.publies if o["cause"] != "retour_capteur"]
    entrees = [e for i, e in enumerate(etats) if e[1] == "alerte" and (i == 0 or etats[i - 1][1] != "alerte")]
    premiere = None
    if entrees:
        t_al = datetime.fromisoformat(entrees[0][0].replace("Z", "+00:00"))
        premiere = ((t_al - debut).total_seconds(), entrees[0][2])
    return {"trames": len(trames), "t_franchi": t_franchi, "entrees": len(entrees), "premiere": premiere}


def main():
    sortie_csv = sys.argv[sys.argv.index("--csv") + 1] if "--csv" in sys.argv else None
    nums = sorted(p.name[9:11] for p in (RACINE / "donnees" / "scenarios").glob("scenario_[01][0-9]_*.csv")
                  if p.name[9:11] not in ("00",))
    ok = ko = 0
    detail = []
    for num in nums:
        for mode, reglage, periode in MODES:
            r = rejouer(num, mode, reglage)
            pb = []
            retard = None
            if num in ("07", "11"):
                if r["entrees"]:
                    pb.append(f"{r['entrees']} fausse(s) alerte(s)")
            elif r["t_franchi"] is None:
                pb.append("seuil jamais franchi (scénario à revoir)")
            elif not r["premiere"]:
                pb.append("alerte manquée")
            else:
                retard = (r["premiere"][0] - r["t_franchi"]) / 60
                if retard > periode:
                    pb.append(f"retard {retard:.0f} min > période {periode} min")
                if r["entrees"] > 3:
                    pb.append(f"clignotement : {r['entrees']} entrées en alerte")
            bon = not pb
            ok += bon
            ko += not bon
            if not r["premiere"]:
                txt = "aucune alerte"
            elif retard is not None:
                txt = (f"1re alerte {retard:+.0f} min / franchissement ({r['premiere'][1]}), "
                       f"{r['entrees']} entrée(s) en alerte")
            else:
                txt = (f"1re alerte à t+{r['premiere'][0] / 3600:.1f} h ({r['premiere'][1]}), "
                       f"{r['entrees']} entrée(s) en alerte")
            print(f"  {'OK   ' if bon else 'ÉCHEC'}  crue {num} {NOMS[mode]:<11} : {r['trames']:>4} trames, {txt}"
                  + ("" if bon else "  <- " + " ; ".join(pb)))
            detail.append({"scenario": num, "mode": NOMS[mode], "trames": r["trames"],
                           "retard_alerte_moteur_min": "" if retard is None else round(retard),
                           "cause": r["premiere"][1] if r["premiere"] else "", "entrees_alerte": r["entrees"],
                           "resultat": "réussi" if bon else "échoué: " + " ; ".join(pb)})
    if sortie_csv:
        with open(sortie_csv, "w", encoding="utf-8", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=list(detail[0]))
            w.writeheader()
            w.writerows(detail)
    print(f"\n{ok} réussi(s), {ko} échec(s)")
    return ko == 0


if __name__ == "__main__":
    sys.exit(0 if main() else 1)
