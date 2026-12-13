# main_m2.py : essai M2 sur le matériel (LoPy4 -> RAK -> ChirpStack -> Node-RED).
# Rejoue des extraits de crue du dépôt (donnees/scenarios) en accéléré, dans
# plusieurs modes d'émission, avec la logique exacte du banc PC (modes_m2.py).
# Chaque passage a son propre node_id, pour séparer les essais dans la base.
# Journal : console série et /flash/m2_journal.csv (relu après l'essai).
# Pour l'utiliser au démarrage : copier en /flash/main.py, avec modes_m2.py,
# les extraits CSV et secrets.py (APP_EUI, APP_KEY, jamais dans Git).

from network import LoRa
import socket, time, struct, ubinascii
import secrets
import modes_m2 as M

# ---------------- CONFIG ----------------
# (fichier, mode, réglage, node_id)
PASSAGES = [
    ('/flash/extrait_08.csv', 'naif', 'defaut', 71),
    ('/flash/extrait_08.csv', 'fixe', 'defaut', 72),
    ('/flash/extrait_08.csv', 's4', 'defaut', 73),
    ('/flash/extrait_08.csv', 's4v1', 's4-regle', 74),
    ('/flash/extrait_04.csv', 'naif', 'defaut', 51),
    ('/flash/extrait_04.csv', 'fixe', 'defaut', 52),
    ('/flash/extrait_04.csv', 's4', 'defaut', 53),
    ('/flash/extrait_04.csv', 's4v1', 's4-regle', 54),
]
FACTEUR = 37.5           # 5 min simulées -> 8 s réelles (duty cycle 1 % en SF7 : >= 6,2 s)
PAUSE_ENTRE_S = 30       # pause entre deux passages
DR = 5                   # DR5 = SF7
BATT = 0xFF              # batterie inconnue
JOURNAL = '/flash/m2_journal.csv'
# ----------------------------------------


def lire(chemin):
    pts = []
    with open(chemin) as f:
        f.readline()
        for ligne in f:
            c = ligne.strip().split(';')
            if len(c) >= 3:
                pts.append((int(c[0]), int(c[2])))
    return pts


def trame(node_id, seq, h, alerte, next_min):
    # 12 octets, contrat v1.2/v1.3 : bit 0 = seuil atteint, octets 9-11 à 0.
    return struct.pack('>HHBHBB3s', node_id, h, BATT, seq, 1 if alerte else 0, next_min, b'\x00' * 3)


def log(f, texte):
    print(texte)
    f.write(texte + '\n')
    f.flush()


# Pycom 1.18 : time.ticks_diff(ancien, nouveau), ordre inverse de MicroPython actuel.

def main():
    lora = LoRa(mode=LoRa.LORAWAN, region=LoRa.EU868, adr=False)
    lora.join(activation=LoRa.OTAA,
              auth=(ubinascii.unhexlify(secrets.APP_EUI), ubinascii.unhexlify(secrets.APP_KEY)),
              timeout=0, dr=DR)
    while not lora.has_joined():
        time.sleep(5)
        print('join en cours...')
    s = socket.socket(socket.AF_LORA, socket.SOCK_RAW)
    s.setsockopt(socket.SOL_LORA, socket.SO_DR, DR)
    s.bind(1)                                       # fPort 1 (contrat v1.5)
    s.setblocking(True)

    f = open(JOURNAL, 'w')
    log(f, 'type;passage;fichier;mode;reglage;node_id;t_s;hauteur_mm;alerte;seq;ms_depuis_debut')
    for n, (fichier, mode, reglage, node_id) in enumerate(PASSAGES):
        pts = lire(fichier)
        etat = {'seq': 0}
        t0 = time.ticks_ms()
        log(f, 'debut;%d;%s;%s;%s;%d;;;;;0' % (n, fichier, mode, reglage, node_id))

        def emettre(t, h, alerte, next_min):
            cible = int(t * 1000 / FACTEUR)
            reste = cible - time.ticks_diff(t0, time.ticks_ms())
            if reste > 0:
                time.sleep_ms(reste)
            etat['seq'] += 1
            s.send(trame(node_id, etat['seq'], h, alerte, next_min))
            log(f, 'trame;%d;%s;%s;%s;%d;%d;%d;%d;%d;%d' % (n, fichier, mode, reglage, node_id, t, h,
                1 if alerte else 0, etat['seq'], time.ticks_diff(t0, time.ticks_ms())))

        trames, retard, mesures, t_franchi = M.rejouer(pts, mode, reglage, emettre)
        log(f, 'fin;%d;%s;%s;%s;%d;%s;%s;%d;%d;%d' % (n, fichier, mode, reglage, node_id,
            '' if t_franchi is None else t_franchi, '' if retard is None else retard,
            trames, mesures, time.ticks_diff(t0, time.ticks_ms())))
        # fin : t_s = instant de franchissement (témoin), hauteur_mm = retard d'alerte (s simulées),
        #       alerte = trames émises, seq = mesures prises
        time.sleep(PAUSE_ENTRE_S)
    log(f, 'termine;;;;;;;;;;')
    f.close()


main()
