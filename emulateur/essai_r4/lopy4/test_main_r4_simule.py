# Test de main_r4.py sur PC, avec une pile LoRa simulée (pas de carte) :
#   python3 test_main_r4_simule.py
# Simule une coupure radio (pas d'acquittement) entre le 6e et le 15e envoi
# actuel, puis vérifie le rattrapage : seq d'origine, bit 0x40, une seule
# ancienne trame par cycle, aucune perdue, ordre conservé.
import os, sys, types, struct, binascii, tempfile

ICI = os.path.dirname(os.path.abspath(__file__))
tmp = tempfile.mkdtemp()
envoyees = []                    # (octets, acquittée)
COUPURE = range(6, 16)           # numéros d'envoi (1, 2, ...) sans acquittement


class Arret(Exception):
    pass


class FauxLoRa:
    LORAWAN = EU868 = OTAA = 0
    TX_PACKET_EVENT, TX_FAILED_EVENT = 1, 2
    def __init__(self, **k): self.ev = 0
    def join(self, **k): pass
    def has_joined(self): return True
    def events(self):
        e, self.ev = self.ev, 0
        return e


lora = None


class FauxSocket:
    def setsockopt(self, *a): pass
    def setblocking(self, b): pass
    def bind(self, port): pass
    def send(self, octets):
        n = len(envoyees) + 1
        ack = n not in COUPURE
        envoyees.append((bytes(octets), ack))
        lora.ev = FauxLoRa.TX_PACKET_EVENT if ack else FauxLoRa.TX_FAILED_EVENT
        if n > 45:
            raise Arret()


def fabrique_lora(**k):
    global lora
    lora = FauxLoRa()
    return lora


network = types.ModuleType('network'); network.LoRa = FauxLoRa
FauxLoRa.__new__ = lambda cls, **k: object.__new__(cls)
sock = types.ModuleType('socket')
sock.AF_LORA = sock.SOCK_RAW = sock.SOL_LORA = sock.SO_DR = sock.SO_CONFIRMED = 0
sock.socket = lambda *a: FauxSocket()
secrets = types.ModuleType('secrets'); secrets.APP_EUI = secrets.APP_KEY = '00'
horloge = [0.0]
fauxtime = types.ModuleType('time')
fauxtime.sleep = lambda s: horloge.__setitem__(0, horloge[0] + s)
fauxtime.time = lambda: horloge[0]
for nom, mod in (('network', network), ('socket', sock), ('secrets', secrets), ('ubinascii', binascii), ('time', fauxtime)):
    sys.modules[nom] = mod

src = open(os.path.join(ICI, 'main_r4.py'), encoding='utf-8').read()
src = src.replace("'/flash/r4_journal.csv'", repr(os.path.join(tmp, 'journal.csv')))
src = src.replace('lora = LoRa(', 'lora = __fabrique__(')
try:
    exec(compile(src, 'main_r4.py', 'exec'), {'__name__': '__main__', '__fabrique__': fabrique_lora})
except Arret:
    pass

ok = True
def verifier(nom, cond):
    global ok
    ok &= bool(cond)
    print(('  OK     ' if cond else '  ÉCHEC  ') + nom)

t = [(struct.unpack('>HHBHBB3s', o), a) for o, a in envoyees]
actuelles = [(x, a) for x, a in t if not x[4] & 0x40]
rattrapees = [(x, a) for x, a in t if x[4] & 0x40]
perdues = [x[3] for x, a in actuelles if not a]
recues_r = [x[3] for x, a in rattrapees if a]
verifier('trames de 12 octets, node_id 78, octets 9-11 à 0',
         all(len(o) == 12 and o[9:] == b'\x00\x00\x00' for o, a in envoyees) and all(x[0] == 78 for x, a in t))
verifier('seq des trames actuelles continu', [x[3] for x, a in actuelles] == list(range(1, len(actuelles) + 1)))
verifier('mesures perdues pendant la coupure : %d' % len(perdues), len(perdues) >= 5)
verifier('toutes rattrapées, dans l\'ordre, avec leur seq d\'origine', recues_r == perdues)
verifier('bit 0x40 levé sur chaque trame rattrapée, jamais sur une actuelle',
         all(x[4] & 0x40 for x, a in rattrapees) and not any(x[4] & 0x40 for x, a in actuelles))
# Une trame rattrapée ne part qu'après une trame actuelle acquittée, et une seule par cycle.
precedent_ok = True
for (x, a) in t:
    if x[4] & 0x40:
        precedent_ok &= derniere_actuelle_ok and not deja
        deja = True
    else:
        derniere_actuelle_ok, deja = a, False
verifier('une seule ancienne trame par cycle, après une actuelle acquittée', precedent_ok)
verifier('tampon vide à la fin', open(os.path.join(tmp, 'journal.csv')).read().strip().splitlines()[-1].startswith('tampon=0'))
sys.exit(0 if ok else 1)
