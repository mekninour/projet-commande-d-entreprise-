# Test de main_r6.py sur PC, avec une pile LoRa simulée (pas de carte) :
#   python3 test_main_r6_simule.py
# Vérifie : trames de 12 octets, bit 0 selon le seuil, lecture du descendant
# après un envoi, seuil appliqué aux trames suivantes, cycle continu sans message.
import os, sys, types, struct, binascii, tempfile, time as vrai_time

ICI = os.path.dirname(os.path.abspath(__file__))
FW = os.path.join(ICI, 'firmware')
sys.path.insert(0, FW)
tmp = tempfile.mkdtemp()

envoyees, descendants = [], {}      # descendants : n° d'envoi -> (octets, port)
ports = []                          # fPort choisi par bind()


class Arret(Exception):
    pass


class FauxSocket:
    def setsockopt(self, *a): pass
    def setblocking(self, b): pass
    def bind(self, port): ports.append(port)
    def send(self, octets):
        envoyees.append(bytes(octets))
        if len(envoyees) > 40:
            raise Arret()
    def recvfrom(self, n):
        return descendants.pop(len(envoyees), (b'', 0))


class FauxLoRa:
    LORAWAN = EU868 = OTAA = 0
    def __init__(self, **k): pass
    def join(self, **k): pass
    def has_joined(self): return True


network = types.ModuleType('network'); network.LoRa = FauxLoRa
sock = types.ModuleType('socket'); sock.AF_LORA = sock.SOCK_RAW = sock.SOL_LORA = sock.SO_DR = 0
sock.socket = lambda *a: FauxSocket()
secrets = types.ModuleType('secrets'); secrets.APP_EUI = secrets.APP_KEY = '00'
fauxtime = types.ModuleType('time'); fauxtime.sleep = lambda s: None
for nom, mod in (('network', network), ('socket', sock), ('secrets', secrets), ('ubinascii', binascii), ('time', fauxtime)):
    sys.modules[nom] = mod

import config_seuil as C
C.stockage_par_defaut = lambda: C.StockageFichier(os.path.join(tmp, 'seuil.txt'))

src = open(os.path.join(FW, 'main_r6.py'), encoding='utf-8').read()
src = src.replace("'/flash/extrait_08.csv'", repr(os.path.join(FW, 'extrait_08.csv')))
src = src.replace("'/flash/r6_journal.csv'", repr(os.path.join(tmp, 'journal.csv')))

# Après le 10e envoi : seuil à 300 mm, appliqué tout de suite.
descendants[10] = (bytes([1, 0x01, 0x2C, 1]), 10)
# Après le 20e : message invalide (3 octets), à ignorer.
descendants[20] = (bytes([1, 0x01, 0x2C]), 10)
# Après le 30e : désactiver.
descendants[30] = (bytes([1, 0xFF, 0xFF, 1]), 10)
try:
    exec(compile(src, 'main_r6.py', 'exec'), {'__name__': '__main__'})
except Arret:
    pass

ok = True
def verifier(nom, cond):
    global ok
    ok &= bool(cond)
    print(('  OK     ' if cond else '  ÉCHEC  ') + nom)

trames = [struct.unpack('>HHBHBB3s', t) for t in envoyees]
verifier('trames de 12 octets, node_id 60', all(len(t) == 12 for t in envoyees) and all(t[0] == 60 for t in trames))
verifier('uplink sur fPort 1 (contrat v1.5)', ports == [1])
verifier('seq continu 1..41', [t[3] for t in trames] == list(range(1, 42)))
h = [t[1] for t in trames]; b0 = [t[4] & 1 for t in trames]
verifier('avant : seuil défaut 800, bit 0 = (h >= 800)', all(b0[i] == (h[i] >= 800) for i in range(10)))
verifier('après 300 mm : bit 0 = (h >= 300)', all(b0[i] == (h[i] >= 300) for i in range(10, 30)))
verifier('au moins une trame passe à bit 0 = 1 grâce au nouveau seuil', any(b0[i] and h[i] < 800 for i in range(10, 30)))
verifier('après désactivation : bit 0 toujours à 0', not any(b0[30:]))
verifier('seuil désactivé enregistré', open(os.path.join(tmp, 'seuil.txt')).read() == str(0xFFFF))
print(open(os.path.join(tmp, 'journal.csv')).read().count('rejet'), 'rejet(s) dans le journal')
sys.exit(0 if ok else 1)
