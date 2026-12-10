"""Bilan de l'essai R2 (rattrapage) : alertes du moteur, alertes attendues au format G2,
alertes reçues par le serveur de test (ordre, doublons, délais).

    python bilan.py
"""
import csv
import json
import os
import sys
from datetime import datetime

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(ICI, "..", "..", "..", "..", "plateforme", "pi-nodered", "relais_opal"))
from relais_opal import vers_g2  # noqa: E402

J = os.path.join(ICI, "journaux")
NOEUD = 77

def lire_horaire(fichier, cle):
    for ligne in open(os.path.join(J, fichier), encoding="utf-8"):
        if ligne.startswith(cle):
            return ligne.split(":", 1)[1].strip()

coupure = lire_horaire("coupure.txt", "blocage du serveur de test")
deblocage = lire_horaire("retour.txt", "déblocage du serveur de test")

trames = [l for l in open(os.path.join(J, "console_lopy4.txt"), encoding="utf-8") if " trame;" in l]
mesures, alertes = [], []
for ligne in open(os.path.join(J, "mqtt_pi.log"), encoding="utf-8"):
    morceaux = ligne.split(" ", 2)
    if len(morceaux) < 3:
        continue
    if morceaux[1] == f"pce92/mesures/{NOEUD}":
        mesures.append(json.loads(morceaux[2]))
    elif morceaux[1] == f"pce92/alertes/{NOEUD}":
        alertes.append(json.loads(morceaux[2]))

# Alertes G2 attendues : on rejoue les messages du moteur dans le convertisseur du relais.
par_heure = {m["received_at"]: m for m in mesures}
attendues, precedent = [], None
for a in alertes:
    e = vers_g2(a, precedent, par_heure.get(a["received_at"]), "opal/v1/stations")
    precedent = a.get("etat")
    if e:
        attendues.append(e["payload"]["alert_event_id"])

recues = list(csv.DictReader(open(os.path.join(J, "recu_serveur_test.csv"), encoding="utf-8")))
ids = [r["alert_event_id"] for r in recues]
pendant = [r for r in recues if coupure <= r["occurred_at_utc"].replace("Z", "") + "Z" <= deblocage]

print(f"Blocage du serveur de test : {coupure} ; déblocage : {deblocage}")
print(f"Trames émises par le LoPy4 : {len(trames)} ; mesures publiées par S2 : {len(mesures)}")
print(f"Messages du moteur pour le nœud {NOEUD} : {len(alertes)} "
      f"({sum(a['etat'] == 'alerte' for a in alertes)} en alerte)")
print(f"Alertes G2 attendues : {len(attendues)} ; reçues par le serveur de test : {len(ids)}")
print(f"  mêmes alertes, même ordre : {ids == attendues}")
print(f"  doublons : {len(ids) - len(set(ids))} ; marquées dup : {sum(r['dup'] == '1' for r in recues)}")
print(f"  mesurées pendant la coupure : {len(pendant)}")
etats = {}
for r in recues:
    etats[r["event_state"]] = etats.get(r["event_state"], 0) + 1
print(f"  par état : {etats}")
if recues:
    print(f"  première reçue : {recues[0]['recu_a_utc']} ; dernière : {recues[-1]['recu_a_utc']}")
    retards = [(datetime.fromisoformat(r["recu_a_utc"][:23]) - datetime.fromisoformat(r["occurred_at_utc"][:19])).total_seconds()
               for r in recues]
    print(f"  délai mesure -> réception : {min(retards):.0f} s à {max(retards):.0f} s")
