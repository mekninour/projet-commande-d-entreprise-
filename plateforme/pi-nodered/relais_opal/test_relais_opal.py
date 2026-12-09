"""Tests du relais OPAL, sans broker MQTT ni réseau.

Lancer depuis ce dossier :  python test_relais_opal.py
"""
import json
import os
import tempfile
import unittest

from relais_opal import Expediteur, FileAttente, Relais, vers_g2

P = "opal/v1/stations"


def alerte(etat, hauteur=320, seuil=300, heure="2026-12-09T14:30:00.123Z", node=3):
    return {"node_id": node, "site": "ST-VIG-03", "etat": etat, "cause": "seuil", "hauteur_mm": hauteur,
            "seuil_mm": seuil, "tendance": "hausse", "vitesse_mm_h": 12, "temps_avant_depassement_min": None,
            "received_at": heure}


def mesure(seq, heure="2026-12-09T14:30:00.123Z", node=3):
    return {"node_id": node, "seq": seq, "batt_v": 3.65, "received_at": heure}


class Format(unittest.TestCase):
    def test_declenchement(self):
        e = vers_g2(alerte("alerte"), None, mesure(164), P)
        p = e["payload"]
        self.assertEqual(e["topic"], "opal/v1/stations/3/alerts")
        self.assertEqual(p["event_state"], "TRIGGERED")
        self.assertEqual(p["severity"], "CRITICAL")
        self.assertEqual(p["alert_event_id"], "stn3-seq164-20261209T143000Z")
        self.assertEqual(p["occurred_at_utc"], "2026-12-09T14:30:00Z")
        self.assertEqual((p["seq"], p["battery_v"], p["water_level_mm"], p["threshold_mm"]), (164, 3.65, 320, 300))
        self.assertEqual(p["schema_version"], "1.0")

    def test_transitions(self):
        self.assertEqual(vers_g2(alerte("alerte"), "normal", None, P)["payload"]["event_state"], "TRIGGERED")
        self.assertEqual(vers_g2(alerte("alerte"), "alerte", None, P)["payload"]["event_state"], "ACTIVE")
        self.assertEqual(vers_g2(alerte("normal", 280), "alerte", None, P)["payload"]["event_state"], "RESOLVED")
        self.assertIsNone(vers_g2(alerte("normal", 280), "normal", None, P))
        self.assertIsNone(vers_g2(alerte("normal", 280), None, None, P))
        self.assertIsNone(vers_g2(alerte("muet"), "alerte", None, P))

    def test_alerte_sous_le_seuil(self):  # montée rapide avant le seuil
        self.assertEqual(vers_g2(alerte("alerte", 250), None, None, P)["payload"]["severity"], "WARNING")

    def test_mesure_d_une_autre_heure_ignoree(self):
        p = vers_g2(alerte("alerte"), None, mesure(9, heure="2026-12-09T14:00:00.000Z"), P)["payload"]
        self.assertIsNone(p["seq"])
        self.assertTrue(p["alert_event_id"].startswith("stn3-seqNA-"))


class File(unittest.TestCase):
    def setUp(self):
        self.dossier = tempfile.mkdtemp()
        self.chemin = os.path.join(self.dossier, "export_opal.db")

    def test_suite_d_alertes(self):
        r = Relais(FileAttente(self.chemin), P)
        etats = []
        for i, (etat, h) in enumerate([("normal", 200), ("alerte", 310), ("alerte", 330), ("normal", 280), ("normal", 270)]):
            heure = f"2026-12-09T14:{i:02d}:00.000Z"
            r.recevoir("pce92/mesures/3", mesure(100 + i, heure))
            e = r.recevoir("pce92/alertes/3", alerte(etat, h, heure=heure))
            etats.append(e and e["payload"]["event_state"])
        self.assertEqual(etats, [None, "TRIGGERED", "ACTIVE", "RESOLVED", None])
        self.assertEqual(r.file.en_attente(), 3)

    def test_alerte_retenue_rejouee_pas_de_doublon(self):
        r = Relais(FileAttente(self.chemin), P)
        self.assertIsNotNone(r.recevoir("pce92/alertes/3", alerte("alerte")))
        self.assertIsNone(r.recevoir("pce92/alertes/3", alerte("alerte")))   # même message, retenu par Mosquitto
        self.assertEqual(r.file.en_attente(), 1)

    def test_file_et_etat_gardes_au_redemarrage(self):
        r = Relais(FileAttente(self.chemin), P)
        r.recevoir("pce92/alertes/3", alerte("alerte"))
        r.file.db.close()
        r2 = Relais(FileAttente(self.chemin), P)          # le relais redémarre
        self.assertEqual(r2.file.en_attente(), 1)
        e = r2.recevoir("pce92/alertes/3", alerte("alerte", heure="2026-12-09T15:00:00.000Z"))
        self.assertEqual(e["payload"]["event_state"], "ACTIVE")

    def test_noeuds_separes(self):
        r = Relais(FileAttente(self.chemin), P)
        r.recevoir("pce92/alertes/3", alerte("alerte"))
        e = r.recevoir("pce92/alertes/4", alerte("alerte", node=4))
        self.assertEqual(e["payload"]["event_state"], "TRIGGERED")


class FauxInfo:
    def __init__(self):
        self.accuse = False

    def is_published(self):
        return self.accuse


class FauxClient:
    def __init__(self):
        self.connecte = False
        self.publies = []

    def is_connected(self):
        return self.connecte

    def publish(self, topic, payload, qos):
        info = FauxInfo()
        self.publies.append((topic, json.loads(payload)["alert_event_id"], info))
        return info


class Envoi(unittest.TestCase):
    def setUp(self):
        self.file = FileAttente(os.path.join(tempfile.mkdtemp(), "f.db"))
        r = Relais(self.file, P)
        for i in range(5):  # 5 alertes accumulées pendant la coupure
            r.recevoir("pce92/alertes/3", alerte("alerte", heure=f"2026-12-09T14:{i:02d}:00.000Z"))
        self.client = FauxClient()
        self.exp = Expediteur(self.file, self.client)

    def vider(self, max_pas=100):
        for _ in range(max_pas):
            self.exp.pas()
            if self.exp.en_cours:
                self.exp.en_cours[1].accuse = True

    def test_rien_sans_connexion(self):
        for _ in range(10):
            self.exp.pas()
        self.assertEqual(self.client.publies, [])
        self.assertEqual(self.file.en_attente(), 5)

    def test_au_retour_tout_part_dans_l_ordre_une_fois(self):
        self.client.connecte = True
        self.vider()
        ids = [p[1] for p in self.client.publies]
        self.assertEqual(ids, [f"stn3-seqNA-20261209T14{i:02d}00Z" for i in range(5)])
        self.assertEqual(self.file.en_attente(), 0)

    def test_attend_l_accuse_sans_republier(self):
        self.client.connecte = True
        self.exp.pas()
        self.client.connecte = False      # la connexion tombe avant l'accusé
        for _ in range(10):
            self.exp.pas()
        self.assertEqual(len(self.client.publies), 1)
        self.assertEqual(self.file.en_attente(), 5)
        self.client.connecte = True
        self.client.publies[0][2].accuse = True   # paho l'a renvoyée à la reconnexion : accusé
        self.vider()
        self.assertEqual(len(self.client.publies), 5)
        self.assertEqual(self.file.en_attente(), 0)

    def test_marque_envoyee_avec_l_heure(self):
        self.client.connecte = True
        self.vider()
        n = self.file.db.execute("SELECT COUNT(*) FROM envois WHERE envoye_a IS NOT NULL AND essais = 1").fetchone()[0]
        self.assertEqual(n, 5)


if __name__ == "__main__":
    unittest.main(verbosity=2)
