# main_r6.py : démonstration R6 sur le LoPy4 (seuil capteur modifiable à distance).
# LoPy4 -> passerelle RAK -> ChirpStack -> Node-RED (onglet « R6 – Seuil capteur »).
#
# Le nœud rejoue un extrait de crue (une mesure par cycle) et applique la
# logique du contrat v1.3 :
#   - hauteur >= seuil capteur -> bit 0 de status à 1 et cadence accélérée ;
#   - après chaque envoi (et avant le suivant), lecture sans attente d'un
#     message descendant sur fPort 10 (classe A : il n'arrive qu'après un uplink) ;
#   - le seuil reçu est enregistré en NVS et relu au démarrage ;
#   - sans message descendant, le cycle continue normalement.
# Un confirmed downlink est acquitté automatiquement par la pile Pycom dans
# l'uplink suivant : ChirpStack publie alors l'événement « ack ».
#
# Pour l'utiliser : copier en /flash/main.py avec config_seuil.py, extrait_08.csv
# et secrets.py (APP_EUI, APP_KEY, jamais dans Git).

from network import LoRa
import socket, time, struct, ubinascii
import secrets
import config_seuil as C

# ---------------- CONFIG ----------------
NODE_ID = 1                         # la carte du banc (seuils.csv : Carte LoPy4 du banc)
EXTRAIT = '/flash/extrait_08.csv'   # t_s;date_utc;hauteur_mm (rejoué en boucle)
SEUIL_DEFAUT_MM = 800               # utilisé tant qu'aucun seuil n'a été reçu
PERIODE_CALME_S = 30                # cadence accélérée pour la démo (réel : 60 min)
PERIODE_ACTIVE_S = 12               # seuil capteur atteint (réel : 15 min) ; >= 6,2 s en SF7
DR = 5                              # DR5 = SF7
BATT = 0xFF                         # batterie inconnue
JOURNAL = '/flash/r6_journal.csv'
# ----------------------------------------


def lire(chemin):
    h = []
    with open(chemin) as f:
        f.readline()
        for ligne in f:
            c = ligne.strip().split(';')
            if len(c) >= 3:
                h.append(int(c[2]))
    return h


def trame(seq, water_mm, status, next_min):
    return struct.pack('>HHBHBB3s', NODE_ID, water_mm, BATT, seq & 0xFFFF, status, next_min, b'\x00' * 3)


def log(f, texte):
    print(texte)
    f.write(texte + '\n')
    f.flush()


def main():
    seuil = C.SeuilCapteur(SEUIL_DEFAUT_MM, C.stockage_par_defaut())
    hauteurs = lire(EXTRAIT)

    lora = LoRa(mode=LoRa.LORAWAN, region=LoRa.EU868, adr=False)
    lora.join(activation=LoRa.OTAA,
              auth=(ubinascii.unhexlify(secrets.APP_EUI), ubinascii.unhexlify(secrets.APP_KEY)),
              timeout=0, dr=DR)
    while not lora.has_joined():
        time.sleep(5)
        print('join en cours...')
    s = socket.socket(socket.AF_LORA, socket.SOCK_RAW)
    s.setsockopt(socket.SOL_LORA, socket.SO_DR, DR)
    s.setblocking(True)

    f = open(JOURNAL, 'a')
    log(f, 'demarrage;seuil_mm=%s;enregistre=%s' % (seuil.actif, seuil.enregistre))

    def ecouter():
        recu = C.lire_descendant(s)
        if recu is not None:
            port, data = recu
            texte = seuil.traiter(port, data)
            log(f, 'descendant;port=%d;%s;%s' % (port, ubinascii.hexlify(data).decode(), texte))

    seq = 0
    i = 0
    while True:
        h = hauteurs[i % len(hauteurs)]
        i += 1
        ecouter()                                   # message arrivé après l'envoi précédent
        status = seuil.bit_status(h)
        periode = PERIODE_ACTIVE_S if status else PERIODE_CALME_S
        seq += 1
        s.send(trame(seq, h, status, max(1, periode // 60)))
        log(f, 'trame;seq=%d;h=%d;seuil=%s;bit0=%d' % (seq, h, seuil.actif, status))
        ecouter()                                   # fenêtres RX1/RX2 de cet envoi
        time.sleep(periode)


main()
