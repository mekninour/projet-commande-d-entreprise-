"""Serveur MQTT minimal qui joue le rôle d'OPAL pendant un essai (sans dépendance).

Il accepte les connexions, répond aux PUBLISH QoS 0/1 (PUBACK) et aux PINGREQ, et écrit
chaque message reçu dans un fichier CSV. Il ne gère ni abonnements ni authentification :
il sert seulement à vérifier ce que le relais envoie.

    python recepteur_test.py --port 1884 --csv recu.csv
"""
import argparse
import csv
import json
import socket
import threading
from datetime import datetime, timezone

verrou = threading.Lock()


def lire(sock, n):
    data = b""
    while len(data) < n:
        bloc = sock.recv(n - len(data))
        if not bloc:
            raise ConnectionError("connexion fermée")
        data += bloc
    return data


def lire_paquet(sock):
    entete = lire(sock, 1)[0]
    longueur, mult = 0, 1
    while True:
        o = lire(sock, 1)[0]
        longueur += (o & 0x7F) * mult
        mult *= 128
        if not o & 0x80:
            break
    return entete, lire(sock, longueur)


def client(sock, adresse, chemin_csv):
    print(f"connexion de {adresse}", flush=True)
    try:
        while True:
            entete, corps = lire_paquet(sock)
            genre = entete >> 4
            if genre == 1:                                   # CONNECT
                sock.sendall(b"\x20\x02\x00\x00")
            elif genre == 3:                                 # PUBLISH
                qos = (entete >> 1) & 3
                dup = bool(entete & 8)
                n = int.from_bytes(corps[:2], "big")
                topic = corps[2:2 + n].decode("utf-8")
                i = 2 + n
                if qos:
                    msg_id = corps[i:i + 2]
                    i += 2
                charge = corps[i:].decode("utf-8")
                try:
                    p = json.loads(charge)
                except ValueError:
                    p = {}
                heure = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3] + "Z"
                with verrou, open(chemin_csv, "a", newline="", encoding="utf-8") as f:
                    csv.writer(f).writerow([heure, topic, p.get("alert_event_id"), p.get("event_state"),
                                            p.get("occurred_at_utc"), int(dup), charge])
                print(f"{heure} {topic} {p.get('alert_event_id')} {p.get('event_state')}{' (dup)' if dup else ''}",
                      flush=True)
                if qos == 1:
                    sock.sendall(b"\x40\x02" + msg_id)
            elif genre == 12:                                # PINGREQ
                sock.sendall(b"\xd0\x00")
            elif genre == 14:                                # DISCONNECT
                break
    except (ConnectionError, OSError) as e:
        print(f"fin de {adresse} : {e}", flush=True)
    finally:
        sock.close()


def main():
    a = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    a.add_argument("--hote", default="127.0.0.1")
    a.add_argument("--port", type=int, default=1884)
    a.add_argument("--csv", default="recu.csv")
    o = a.parse_args()
    with open(o.csv, "a", newline="", encoding="utf-8") as f:
        if f.tell() == 0:
            csv.writer(f).writerow(["recu_a_utc", "topic", "alert_event_id", "event_state",
                                    "occurred_at_utc", "dup", "payload"])
    s = socket.socket()
    s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    s.bind((o.hote, o.port))
    s.listen()
    print(f"en écoute sur {o.hote}:{o.port}, messages dans {o.csv}", flush=True)
    while True:
        c, adr = s.accept()
        threading.Thread(target=client, args=(c, adr, o.csv), daemon=True).start()


if __name__ == "__main__":
    main()
