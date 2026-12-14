# main_r4.py : essai R4 (perte radio) sur le LoPy4, avec le tampon R3 du nœud.
# LoPy4 -> passerelle RAK -> ChirpStack -> Node-RED (S2 : « trame en retard »).
#
# Même logique que le banc PC (emulateur/src/rattrapage_r3.cpp) et que le
# firmware d'essai ESP32 (../firmware/src/main.cpp) :
#   - chaque trame actuelle est envoyée en mode confirmé (acquittement attendu) ;
#   - sans acquittement, la mesure part dans le tampon (64 au plus, la plus
#     ancienne est écrasée), avec son seq d'origine ;
#   - après une trame actuelle acquittée, une seule ancienne mesure est renvoyée
#     par cycle, avec son seq d'origine et le bit 6 de status (0x40, rattrapage,
#     contrat v1.5), sinon la plateforme la prendrait pour la mesure actuelle (A7) ;
#   - une trame de rattrapage non acquittée retourne dans le tampon.
# Les octets 9 à 11 restent à 0 (l'option « âge de la mesure » du contrat
# demande l'accord de Brest).
#
# Pour l'utiliser : copier en /flash/main.py avec secrets.py (APP_EUI, APP_KEY,
# jamais dans Git). Ajouter le node_id dans plateforme/config/seuils.csv.

from network import LoRa
import socket, time, struct, ubinascii
import secrets

# ---------------- CONFIG ----------------
NODE_ID = 1                   # la carte du banc (seuils.csv : Carte LoPy4 du banc)
SEUIL_MM = 300                # bit 0 de status (seuil capteur)
PERIODE_S = 60                # une mesure par minute pour l'essai ; >= 6,2 s en SF7
PAUSE_RATTRAPAGE_S = 10       # entre la trame actuelle et la trame rattrapée
ATTENTE_ACK_S = 12            # fin des fenêtres RX1/RX2 et des répétitions
CAPACITE = 64                 # comme R3_CAPACITE_MAX
DR = 5                        # DR5 = SF7
BATT = 0xFF                   # batterie inconnue
RATTRAPAGE = 0x40             # bit 6 de status, contrat v1.5 (0x20 = défaut radio)
JOURNAL = '/flash/r4_journal.csv'
# ----------------------------------------


def trame(seq, water_mm, status, next_min):
    return struct.pack('>HHBHBB3s', NODE_ID, water_mm, BATT, seq & 0xFFFF, status, next_min, b'\x00' * 3)


class Tampon:
    """File circulaire de (seq_origine, hauteur_mm), comme rattrapage_r3.cpp."""

    def __init__(self, capacite=CAPACITE):
        self.capacite = max(1, capacite)
        self.file = []
        self.ecrases = 0

    def empiler(self, seq, h):
        while len(self.file) >= self.capacite:
            self.file.pop(0)
            self.ecrases += 1
        self.file.append((seq, h))

    def remettre_en_tete(self, seq, h):
        # Rattrapage non acquitté : il repart en premier au cycle suivant.
        if len(self.file) >= self.capacite:
            self.ecrases += 1
            return
        self.file.insert(0, (seq, h))

    def depiler(self):
        return self.file.pop(0) if self.file else None

    def __len__(self):
        return len(self.file)


def log(f, texte):
    print(texte)
    f.write(texte + '\n')
    f.flush()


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
    s.setsockopt(socket.SOL_LORA, socket.SO_CONFIRMED, True)
    s.setblocking(True)

    def envoyer(seq, h, rattrapage):
        status = (0x01 if h >= SEUIL_MM else 0) | (RATTRAPAGE if rattrapage else 0)
        lora.events()                                   # efface les événements anciens
        s.send(trame(seq, h, status, max(1, PERIODE_S // 60)))
        debut = time.time()
        while time.time() - debut < ATTENTE_ACK_S:
            ev = lora.events()
            if ev & LoRa.TX_FAILED_EVENT:
                return False
            if ev & LoRa.TX_PACKET_EVENT:
                return True
            time.sleep(0.2)
        return False

    tampon = Tampon()
    f = open(JOURNAL, 'a')
    log(f, 'demarrage;node_id=%d;periode_s=%d' % (NODE_ID, PERIODE_S))
    seq = 0
    while True:
        h = 100 + (seq % 20) * 5                       # 100 à 195 mm, sous le seuil
        seq += 1
        ok = envoyer(seq, h, False)
        log(f, 'actuelle;seq=%d;h=%d;%s' % (seq, h, 'ACQUITTE' if ok else 'NON_ACQUITTE'))
        if not ok:
            tampon.empiler(seq, h)
        elif len(tampon):
            time.sleep(PAUSE_RATTRAPAGE_S)
            ancien_seq, ancien_h = tampon.depiler()
            ok_r = envoyer(ancien_seq, ancien_h, True)
            log(f, 'rattrapage;seq=%d;h=%d;%s' % (ancien_seq, ancien_h, 'ACQUITTE' if ok_r else 'NON_ACQUITTE'))
            if not ok_r:
                tampon.remettre_en_tete(ancien_seq, ancien_h)
        log(f, 'tampon=%d;ecrases=%d' % (len(tampon), tampon.ecrases))
        time.sleep(PERIODE_S)


main()
