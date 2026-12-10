# PCE 92 – M5 – Programme de mesure de consommation pour le LoPy4 (Pycom, MicroPython).
#
# Met la carte dans un état à la fois, pendant une durée fixe, pour lire son courant au
# multimètre (ou à l'INA219). Cycle automatique, recommencé après chaque sommeil :
#   1  éveil      : processeur éveillé, radio LoRa au repos              (20 s) -> i_eveil
#   2  réception  : radio LoRa en écoute continue                         (20 s) -> i_reception
#   3  émission   : 3 trames SF12 à la suite (radio presque tout le temps
#                   en émission, environ 4 s)                                     -> i_emission
#   4  trames     : 3 trames de 12 octets en SF7 (LoRaWAN si secrets.py est
#                   présent, avec ses fenêtres de réception ; sinon LoRa simple) -> profil INA219
#   5  sommeil    : sommeil profond, radio coupée                         (60 s) -> i_sommeil
# Avant chaque état, la LED clignote en bleu autant de fois que son numéro. Elle reste
# éteinte pendant la mesure. Chaque état est aussi écrit sur la console : ETAT <nom> / FIN <nom>.
#
# Installation : copier ce fichier en /flash/main.py (garder l'ancien main.py sous un autre
# nom et le remettre après la séance), puis débrancher l'USB et alimenter par la batterie :
# le cycle démarre seul. Voir ../README.md.
#
# Règle radio : en 868 MHz, une émission ne doit pas dépasser 1 % du temps (36 s par heure).
# Le temps d'émission est compté (mémoire non volatile, gardée pendant le sommeil) : au-delà
# de 30 s dans l'heure, les états 3 et 4 sont sautés jusqu'à l'heure suivante.
#
# Écrit pour le firmware Pycom 1.18 (celui des essais de l'équipe). Pas de time.ticks_diff :
# son ordre d'arguments est inversé sur ce firmware ; les durées sont mesurées avec Timer.Chrono.

import machine
import pycom
import socket
import struct
import time
from machine import Timer
from network import LoRa

DUREE_STABLE_S = 20
DUREE_SOMMEIL_S = 60
PUISSANCE_DBM = 14                 # limite légale en Europe (le L1 supposait 22 dBm)
FREQUENCE_HZ = 868100000
NODE_ID_TEST = 90                  # node_id des trames de test (à ajouter dans seuils.csv si besoin)
MAX_EMISSION_MS_PAR_HEURE = 30000  # marge sous les 36 s autorisées
TEMPS_ANTENNE_MS = {7: 62, 10: 412, 12: 1483}   # 12 octets + en-tête LoRaWAN (L1, annexe B)

chrono = Timer.Chrono()


def couper_wifi_bluetooth():
    # Le Wi-Fi du LoPy4 démarre souvent tout seul (point d'accès Pycom) et consomme environ
    # 100 mA : on le coupe, ainsi que le Bluetooth, pour ne mesurer que ce que fait le nœud.
    try:
        from network import WLAN
        WLAN().deinit()
    except Exception:
        pass
    try:
        from network import Bluetooth
        Bluetooth().deinit()
    except Exception:
        pass


def clignoter(n):
    for _ in range(n):
        pycom.rgbled(0x000020)
        time.sleep_ms(150)
        pycom.rgbled(0x000000)
        time.sleep_ms(350)
    time.sleep_ms(1000)


def annoncer(nom):
    print("ETAT %s %d" % (nom, time.time()))


def terminer(nom, details=""):
    print("FIN %s %d %s" % (nom, time.time(), details))


# --- Règle des 1 % (mémoire non volatile pycom.nvs, gardée pendant le sommeil profond) ---
def nvs(cle, defaut=0):
    try:
        v = pycom.nvs_get(cle)
        return defaut if v is None else v
    except Exception:
        return defaut


def emission_autorisee(duree_ms):
    maintenant = time.time()
    debut = nvs("conso_h0")
    if maintenant - debut >= 3600 or maintenant < debut:
        pycom.nvs_set("conso_h0", maintenant)
        pycom.nvs_set("conso_tx", 0)
    if nvs("conso_tx") + duree_ms > MAX_EMISSION_MS_PAR_HEURE:
        print("SAUT : %d ms d'émission déjà utilisés dans l'heure (règle des 1 %%)" % nvs("conso_tx"))
        return False
    return True


def compter_emission(ms):
    pycom.nvs_set("conso_tx", nvs("conso_tx") + int(ms))


def trame(seq, h):
    # 12 octets du contrat : niveau h mm, batterie inconnue, status 0, next_min 30.
    return struct.pack(">HHBHBB3s", NODE_ID_TEST, h, 0xFF, seq, 0, 30, b"\x00" * 3)


def lora_simple(sf):
    lora = LoRa(mode=LoRa.LORA, region=LoRa.EU868, frequency=FREQUENCE_HZ,
                tx_power=PUISSANCE_DBM, bandwidth=LoRa.BW_125KHZ, sf=sf, coding_rate=LoRa.CODING_4_5)
    s = socket.socket(socket.AF_LORA, socket.SOCK_RAW)
    s.setblocking(True)
    return lora, s


# --- Les états ----------------------------------------------------------------------
def etat_eveil(lora):
    clignoter(1)
    lora.power_mode(LoRa.TX_ONLY)      # radio au repos entre deux émissions
    annoncer("eveil")
    time.sleep(DUREE_STABLE_S)
    terminer("eveil")


def etat_reception(lora):
    clignoter(2)
    lora.power_mode(LoRa.ALWAYS_ON)    # récepteur allumé en permanence
    annoncer("reception")
    time.sleep(DUREE_STABLE_S)
    lora.power_mode(LoRa.TX_ONLY)
    terminer("reception")


def etat_emission():
    if not emission_autorisee(3 * TEMPS_ANTENNE_MS[12]):
        return
    clignoter(3)
    lora, s = lora_simple(12)
    lora.power_mode(LoRa.TX_ONLY)
    annoncer("emission")
    chrono.reset(); chrono.start()
    for seq in range(3):
        s.send(trame(seq, 300))        # bloquant : rend la main à la fin de l'émission
    chrono.stop()
    duree = chrono.read_ms()
    compter_emission(duree)
    terminer("emission", "duree_ms=%d" % duree)


def etat_trames():
    if not emission_autorisee(3 * TEMPS_ANTENNE_MS[7] + 500):
        return
    clignoter(4)
    try:
        import secrets                 # APP_EUI, APP_KEY du nœud (jamais dans Git)
        lorawan = True
    except ImportError:
        lorawan = False
    if lorawan:
        import ubinascii
        lora = LoRa(mode=LoRa.LORAWAN, region=LoRa.EU868, adr=False, tx_power=PUISSANCE_DBM)
        lora.join(activation=LoRa.OTAA, auth=(ubinascii.unhexlify(secrets.APP_EUI),
                                              ubinascii.unhexlify(secrets.APP_KEY)), timeout=0)
        attente = 0
        while not lora.has_joined() and attente < 60:
            time.sleep(1); attente += 1
        if not lora.has_joined():
            print("LoRaWAN : pas de réponse au join, trames en LoRa simple")
            lorawan = False
    if lorawan:
        s = socket.socket(socket.AF_LORA, socket.SOCK_RAW)
        s.setsockopt(socket.SOL_LORA, socket.SO_DR, 5)   # DR5 = SF7
        s.setblocking(True)
    else:
        lora, s = lora_simple(7)
        lora.power_mode(LoRa.TX_ONLY)
    for seq in range(3):
        annoncer("trame_sf7")
        chrono.reset(); chrono.start()
        s.send(trame(seq, 300))
        chrono.stop()
        duree = chrono.read_ms()
        compter_emission(duree)
        terminer("trame_sf7", "duree_ms=%d lorawan=%s" % (duree, lorawan))
        time.sleep(10)                 # laisse passer les fenêtres de réception RX1/RX2


def etat_sommeil(lora):
    clignoter(5)
    lora.power_mode(LoRa.SLEEP)
    pycom.rgbled(0x000000)
    annoncer("sommeil")
    print("Sommeil profond %d s : la carte redémarre au réveil et reprend le cycle." % DUREE_SOMMEIL_S)
    time.sleep_ms(200)
    machine.deepsleep(DUREE_SOMMEIL_S * 1000)


def cycle():
    pycom.heartbeat(False)             # LED éteinte (sinon elle clignote toute seule)
    pycom.rgbled(0x000000)
    couper_wifi_bluetooth()
    time.sleep(5)                      # 5 s pour brancher le multimètre après le démarrage
    lora, _ = lora_simple(7)
    etat_eveil(lora)
    etat_reception(lora)
    etat_emission()
    etat_trames()
    lora, _ = lora_simple(7)
    etat_sommeil(lora)


cycle()
