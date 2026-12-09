"""PCE 92 – Relais OPAL : envoi différé des alertes vers l'extérieur (G2, essai R2).

Le moteur d'alerte publie un objet AL3 sur pce92/alertes/<node_id> (Mosquitto du Pi).
Le relais :
  1. écoute ces alertes, et les mesures de S2 (pour retrouver seq et batterie) ;
  2. les met au format G2 (docs/export_opal.md) : TRIGGERED, ACTIVE ou RESOLVED ;
  3. les range dans une file d'attente SQLite (/data/export_opal.db) ;
  4. les envoie une par une, dans l'ordre, vers le serveur MQTT extérieur (QoS 1).
Une alerte n'est marquée envoyée qu'après l'accusé de réception (PUBACK) du serveur.
Sans Internet, la file se remplit ; au retour, tout part dans l'ordre. Une alerte peut
être reçue deux fois par OPAL (accusé perdu) : alert_event_id permet de l'écarter.

Réglages (variables d'environnement) : voir REGLAGES ci-dessous.
"""
import json
import os
import sqlite3
import threading
import time
from datetime import datetime, timezone

REGLAGES = {
    "LOCAL_HOTE": os.environ.get("LOCAL_HOTE", "localhost"),
    "LOCAL_PORT": int(os.environ.get("LOCAL_PORT", "1883")),
    "OPAL_HOTE": os.environ.get("OPAL_HOTE", "localhost"),
    "OPAL_PORT": int(os.environ.get("OPAL_PORT", "18830")),
    "OPAL_UTILISATEUR": os.environ.get("OPAL_UTILISATEUR", ""),
    "OPAL_MOT_DE_PASSE": os.environ.get("OPAL_MOT_DE_PASSE", ""),
    "OPAL_PREFIXE": os.environ.get("OPAL_PREFIXE", "opal/v1/stations"),
    "FILE": os.environ.get("FILE_ATTENTE", "/data/export_opal.db"),
    "KEEPALIVE_S": int(os.environ.get("KEEPALIVE_S", "20")),
}

SCHEMA = """
CREATE TABLE IF NOT EXISTS envois (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    alert_event_id TEXT NOT NULL UNIQUE,
    topic          TEXT NOT NULL,
    payload        TEXT NOT NULL,
    cree_a         TEXT NOT NULL,      -- mise en file (UTC)
    envoye_a       TEXT,               -- accusé reçu du serveur extérieur (UTC), NULL = à envoyer
    essais         INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS etats (
    node_id INTEGER PRIMARY KEY,
    etat    TEXT NOT NULL              -- dernier état AL3 vu : alerte, normal, muet
);
"""


def maintenant():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3] + "Z"


def heure_g2(received_at):
    """'2026-12-09T14:30:00.123Z' -> '2026-12-09T14:30:00Z' (format G2)."""
    return (received_at or "")[:19] + "Z" if received_at else None


class FileAttente:
    """File d'envoi SQLite. check_same_thread=False + verrou : deux fils l'utilisent."""

    def __init__(self, chemin):
        self.db = sqlite3.connect(chemin, check_same_thread=False)
        self.db.executescript(SCHEMA)
        self.verrou = threading.Lock()

    def etat(self, node_id):
        with self.verrou:
            r = self.db.execute("SELECT etat FROM etats WHERE node_id = ?", (node_id,)).fetchone()
        return r[0] if r else None

    def ajouter(self, node_id, etat, envoi):
        """Enregistre le nouvel état et, s'il y a lieu, l'envoi, dans une seule transaction.
        Renvoie True si l'envoi est nouveau (False : déjà en file, par ex. alerte retenue rejouée)."""
        with self.verrou, self.db:
            self.db.execute("INSERT INTO etats (node_id, etat) VALUES (?, ?) "
                            "ON CONFLICT(node_id) DO UPDATE SET etat = excluded.etat", (node_id, etat))
            if envoi is None:
                return False
            cur = self.db.execute(
                "INSERT OR IGNORE INTO envois (alert_event_id, topic, payload, cree_a) VALUES (?, ?, ?, ?)",
                (envoi["payload"]["alert_event_id"], envoi["topic"],
                 json.dumps(envoi["payload"], ensure_ascii=False), maintenant()))
            return cur.rowcount == 1

    def prochain(self):
        with self.verrou:
            return self.db.execute("SELECT id, topic, payload FROM envois WHERE envoye_a IS NULL "
                                   "ORDER BY id LIMIT 1").fetchone()

    def marquer(self, ident, envoye):
        with self.verrou, self.db:
            if envoye:
                self.db.execute("UPDATE envois SET envoye_a = ?, essais = essais + 1 WHERE id = ?",
                                (maintenant(), ident))
            else:
                self.db.execute("UPDATE envois SET essais = essais + 1 WHERE id = ?", (ident,))

    def en_attente(self):
        with self.verrou:
            return self.db.execute("SELECT COUNT(*) FROM envois WHERE envoye_a IS NULL").fetchone()[0]


def vers_g2(alerte, precedent, mesure, prefixe):
    """Objet AL3 du moteur -> envoi G2 {topic, payload}, ou None s'il n'y a rien à envoyer.
    alerte -> TRIGGERED (si l'état d'avant n'était pas alerte) ou ACTIVE ;
    normal après une alerte -> RESOLVED ; le reste (normal, muet) n'est pas exporté."""
    etat = alerte.get("etat")
    if etat == "alerte":
        etat_g2 = "ACTIVE" if precedent == "alerte" else "TRIGGERED"
    elif etat == "normal" and precedent == "alerte":
        etat_g2 = "RESOLVED"
    else:
        return None
    node_id = int(alerte["node_id"])
    hauteur = alerte.get("hauteur_mm")
    seuil = alerte.get("seuil_mm")
    # seq et batterie ne sont pas dans l'objet AL3 : on les prend dans la mesure de S2
    # de même heure de réception, si elle a été vue.
    if mesure and mesure.get("received_at") != alerte.get("received_at"):
        mesure = None
    seq = mesure.get("seq") if mesure else None
    quand = heure_g2(alerte.get("received_at"))
    compact = (quand or "inconnu").replace("-", "").replace(":", "")
    payload = {
        "schema_version": "1.0",
        "alert_event_id": f"stn{node_id}-seq{seq if seq is not None else 'NA'}-{compact}",
        "event_state": etat_g2,
        "severity": "CRITICAL" if (hauteur is not None and seuil is not None and hauteur >= seuil) else "WARNING",
        "occurred_at_utc": quand,
        "station_id": node_id,
        "water_level_mm": hauteur,
        "threshold_mm": seuil,
        "battery_v": mesure.get("batt_v") if mesure else None,
        "seq": seq,
        "details": {
            "rule": alerte.get("cause"),
            "site": alerte.get("site"),
            "trend": alerte.get("tendance"),
            "speed_mm_h": alerte.get("vitesse_mm_h"),
            "minutes_before_threshold": alerte.get("temps_avant_depassement_min"),
        },
    }
    return {"topic": f"{prefixe}/{node_id}/alerts", "payload": payload}


class Relais:
    def __init__(self, file, prefixe):
        self.file = file
        self.prefixe = prefixe
        self.mesures = {}          # dernière mesure de S2 par nœud

    def recevoir(self, topic, donnees):
        """Traite un message local. Renvoie l'envoi mis en file, ou None."""
        if topic.startswith("pce92/mesures/"):
            self.mesures[int(donnees["node_id"])] = donnees
            return None
        if not topic.startswith("pce92/alertes/"):
            return None
        node_id = int(donnees["node_id"])
        envoi = vers_g2(donnees, self.file.etat(node_id), self.mesures.get(node_id), self.prefixe)
        nouveau = self.file.ajouter(node_id, donnees.get("etat", "inconnu"), envoi)
        return envoi if nouveau else None


class Expediteur:
    """Envoie les alertes en attente une par une, dans l'ordre de la file.
    Une alerte n'est publiée que si le client est connecté. Si la connexion tombe avant
    l'accusé, paho la renvoie lui-même à la reconnexion : on attend donc son accusé sans
    la republier (pas de doublon tant que le relais tourne)."""

    def __init__(self, file, client):
        self.file = file
        self.client = client
        self.en_cours = None              # (id, info paho) publiée, accusé pas encore reçu

    def pas(self):
        """Avance d'un pas. Renvoie l'id confirmé, ou None."""
        if self.en_cours:
            ident, info = self.en_cours
            if not info.is_published():
                return None
            self.file.marquer(ident, True)
            self.en_cours = None
            return ident
        if not self.client.is_connected():
            return None
        ligne = self.file.prochain()
        if ligne is None:
            return None
        ident, topic, payload = ligne
        self.en_cours = (ident, self.client.publish(topic, payload, qos=1))
        return None


def principal():
    import paho.mqtt.client as mqtt          # paho-mqtt < 2 (même image que le moteur)
    r = REGLAGES
    file = FileAttente(r["FILE"])
    relais = Relais(file, r["OPAL_PREFIXE"])
    print(f"[RELAIS] file {r['FILE']} : {file.en_attente()} alerte(s) en attente", flush=True)

    # Côté extérieur (OPAL ou serveur de test) : reconnexion automatique.
    dehors = mqtt.Client(client_id="pce92-relais-opal", clean_session=True)
    if r["OPAL_UTILISATEUR"]:
        dehors.username_pw_set(r["OPAL_UTILISATEUR"], r["OPAL_MOT_DE_PASSE"])
    dehors.reconnect_delay_set(1, 30)
    dehors.on_connect = lambda c, u, f, rc: print(f"[OPAL] connecté (rc={rc}) à {r['OPAL_HOTE']}:{r['OPAL_PORT']}", flush=True)
    dehors.on_disconnect = lambda c, u, rc: print(f"[OPAL] déconnecté (rc={rc}), {file.en_attente()} en attente", flush=True)
    dehors.connect_async(r["OPAL_HOTE"], r["OPAL_PORT"], r["KEEPALIVE_S"])
    dehors.loop_start()

    # Côté local : session persistante, pour que Mosquitto garde les alertes si le relais s'arrête.
    local = mqtt.Client(client_id="pce92-relais-opal-local", clean_session=False)

    def sur_connexion(c, u, f, rc):
        print(f"[LOCAL] connecté (rc={rc})", flush=True)
        c.subscribe([("pce92/alertes/+", 1), ("pce92/mesures/+", 1)])

    def sur_message(c, u, msg):
        try:
            envoi = relais.recevoir(msg.topic, json.loads(msg.payload.decode("utf-8")))
            if envoi:
                p = envoi["payload"]
                print(f"[FILE] {p['alert_event_id']} {p['event_state']} ({file.en_attente()} en attente)", flush=True)
        except Exception as e:                # un message illisible ne doit pas arrêter le relais
            print(f"[ERREUR] {msg.topic} : {e}", flush=True)

    local.on_connect = sur_connexion
    local.on_message = sur_message
    local.connect(r["LOCAL_HOTE"], r["LOCAL_PORT"], 60)
    local.loop_start()

    expediteur = Expediteur(file, dehors)
    while True:
        ident = expediteur.pas()
        if ident is not None:
            print(f"[ENVOYÉ] id {ident} ({file.en_attente()} en attente)", flush=True)
        elif expediteur.en_cours is None:
            time.sleep(0.5)
        else:
            time.sleep(0.05)


if __name__ == "__main__":
    principal()
