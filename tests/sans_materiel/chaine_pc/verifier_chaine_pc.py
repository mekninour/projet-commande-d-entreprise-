"""PCE 92 – Vérifie un passage de la chaîne complète sur PC (voir lancer_chaine_pc.sh).

Entrées : le journal du bus MQTT local (mosquitto_sub -v -t '#'), le CSV reçu par le faux
serveur OPAL (recepteur_test.py) et la base SQLite écrite par Node-RED (S3).
    python3 verifier_chaine_pc.py <bus.log> <opal_recu.csv> <pce92.db>
"""
import csv
import json
import sqlite3
import sys
from collections import Counter, defaultdict

bus, opal_csv, db = sys.argv[1:4]
alertes = defaultdict(list)
evts = Counter()
mesures = Counter()
for ligne in open(bus, encoding="utf-8", errors="replace"):
    topic, _, corps = ligne.strip().partition(" ")
    try:
        d = json.loads(corps)
    except ValueError:
        continue
    if topic.startswith("pce92/alertes/"):
        alertes[d["node_id"]].append((d["etat"], d["cause"]))
    elif topic == "pce92/evenements":
        evts[(d.get("node_id"), d["type"], bool(d.get("en_retard")))] += 1
    elif topic.startswith("pce92/mesures/"):
        mesures[(d["node_id"], d["water_valid"])] += 1
opal = defaultdict(list)
with open(opal_csv, encoding="utf-8") as fh:
    for l in csv.DictReader(fh):
        opal[int(l["topic"].split("/")[3])].append(l["event_state"])
ids = []
with open(opal_csv, encoding="utf-8") as fh:
    ids = [l["alert_event_id"] for l in csv.DictReader(fh)]
conn = sqlite3.connect(db)
en_base = conn.execute("SELECT COUNT(*) FROM mesures").fetchone()[0]
evts_base = dict(conn.execute("SELECT type, COUNT(*) FROM evenements GROUP BY type").fetchall())


def entrees(n):
    a = alertes[n]
    return [c for i, (e, c) in enumerate(a) if e == "alerte" and (i == 0 or a[i - 1][0] != "alerte")]


TESTS = [
    ("C1 normal (nœud 1) : aucune alerte", not entrees(1)),
    ("C2 montée lente (nœud 2) : une alerte « seuil », puis retour à la normale",
     entrees(2) == ["seuil"] and alertes[2][-1][0] == "normal"),
    ("C3 montée rapide (nœud 3) : alerte anticipée « montee_rapide » avant le seuil",
     entrees(3)[:1] == ["montee_rapide"]),
    ("C4 pic isolé (nœud 4) : une alerte isolée (comportement documenté de l'injecteur)",
     len(entrees(4)) == 1 and alertes[4][-1][0] == "normal"),
    ("C5 trames perdues (nœud 5) : 3 événements trames_perdues", evts[(5, "trames_perdues", False)] == 3),
    ("C6 doublon (nœud 6) : 1 doublon en retard, écarté", evts[(6, "doublon", True)] == 1),
    ("C7 mesure invalide (nœud 8) : mesure invalide transmise, aucune alerte",
     mesures[(8, False)] >= 1 and not entrees(8)),
    ("C8 retransmission (nœud 9, format ChirpStack) : 3 perdues, 1 doublon en retard, 3 trames en retard",
     evts[(9, "trames_perdues", False)] == 1 and evts[(9, "doublon", True)] == 1
     and evts[(9, "trame_en_retard", False)] == 3),
    ("C9 stockage S3 : toutes les mesures publiées sont en base", en_base == sum(mesures.values())),
    ("C10 stockage S3 : les événements sont en base", sum(evts_base.values()) == sum(evts.values())),
    ("C11 export OPAL : alerte TRIGGERED puis RESOLVED pour la montée (nœud 2)",
     opal[2][:1] == ["TRIGGERED"] and opal[2][-1:] == ["RESOLVED"]),
    ("C12 export OPAL : alerte anticipée transmise (nœud 3)", opal[3][:1] == ["TRIGGERED"]),
    ("C13 export OPAL : rien pour les nœuds sans alerte (1, 5, 6, 8, 9)",
     not any(opal[n] for n in (1, 5, 6, 8, 9))),
    ("C14 export OPAL : identifiants d'alerte uniques", len(ids) == len(set(ids)) and ids),
]
ok = 0
for nom, cond in TESTS:
    print(("  OK     " if cond else "  ÉCHEC  ") + nom)
    ok += bool(cond)
print(f"\n  (bus : {sum(mesures.values())} mesures, {sum(evts.values())} événements, "
      f"{sum(len(v) for v in alertes.values())} états d'alerte ; OPAL : {len(ids)} message(s) ; base : {en_base} mesures)")
print(f"\n{ok} réussi(s), {len(TESTS) - ok} échec(s)")
sys.exit(0 if ok == len(TESTS) else 1)
