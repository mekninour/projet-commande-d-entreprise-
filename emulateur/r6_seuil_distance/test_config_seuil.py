# Tests R6 sur PC (CPython, sans carte ni radio) : python3 test_config_seuil.py
import os, sys, tempfile
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), 'firmware'))
import config_seuil as C

reussis = echecs = 0


def verifier(nom, cond, detail=''):
    global reussis, echecs
    if cond:
        reussis += 1
        print('  OK     ' + nom)
    else:
        echecs += 1
        print('  ÉCHEC  ' + nom + ('  ' + str(detail) if detail else ''))


def rejete(port, data):
    try:
        C.decoder_commande(port, data)
        return False
    except C.CommandeRejetee:
        return True


print('Encodage / décodage (contrat v1.3)')
verifier('450 mm immédiat = 01 01 C2 01', C.encoder_commande(450) == bytes([1, 1, 0xC2, 1]), C.encoder_commande(450).hex())
verifier('désactiver = 01 FF FF 01', C.encoder_commande(None) == bytes([1, 0xFF, 0xFF, 1]))
verifier('sans « immédiat » : flags 00', C.encoder_commande(450, immediat=False)[3] == 0)
verifier('décoder 01 01 C2 01', C.decoder_commande(10, bytes([1, 1, 0xC2, 1])) == (450, True))
verifier('décoder FFFF = désactivé', C.decoder_commande(10, bytes([1, 0xFF, 0xFF, 1])) == (None, True))
verifier('décoder 0 mm', C.decoder_commande(10, bytes([1, 0, 0, 0])) == (0, False))
verifier('aller-retour 0..65534', all(C.decoder_commande(10, C.encoder_commande(v)) == (v, True) for v in range(0, 65535, 7)))
verifier('bits réservés de flags ignorés', C.decoder_commande(10, bytes([1, 1, 0xC2, 0xFF])) == (450, True))
verifier('rejet : port 2', rejete(2, bytes([1, 1, 0xC2, 1])))
verifier('rejet : 3 octets', rejete(10, bytes([1, 1, 0xC2])))
verifier('rejet : 5 octets', rejete(10, bytes([1, 1, 0xC2, 1, 0])))
verifier('rejet : vide', rejete(10, b''))
verifier('rejet : type_cmd 02', rejete(10, bytes([2, 1, 0xC2, 1])))
for v in (65535, -1):
    try:
        C.encoder_commande(v)
        verifier('encodeur refuse %d' % v, False)
    except C.CommandeRejetee:
        verifier('encodeur refuse %d' % v, True)

print('Seuil capteur, bit 0 et persistance')
m = C.StockageMemoire()
s = C.SeuilCapteur(800, m)
verifier('défaut firmware sans mémoire', s.actif == 800 and s.enregistre is None)
verifier('bit 0 : 799 -> 0, 800 -> 1', s.bit_status(799) == 0 and s.bit_status(800) == 1)
verifier('bit 0 : mesure invalide -> 0', s.bit_status(0xFFFF) == 0)
verifier('autre port ignoré', s.traiter(2, b'\x00\x3c') is None and s.nb_recues == 0)
r = s.traiter(10, bytes([1, 1, 0xC2, 1]))
verifier('450 immédiat appliqué', s.actif == 450 and m.valeur == 450, r)
verifier('bit 0 suit le nouveau seuil', s.bit_status(500) == 1 and s.bit_status(449) == 0)
s.traiter(10, bytes([1, 1, 0xC2, 1]))
verifier('même valeur : pas de nouvelle écriture', m.ecritures == 1, m.ecritures)
s2 = C.SeuilCapteur(800, m)
verifier('redémarrage : 450 relu en mémoire', s2.actif == 450)
r = s2.traiter(10, bytes([1, 1, 0xC2]))
verifier('message invalide : rejeté sans exception, seuil gardé', r.startswith('rejet') and s2.actif == 450 and s2.nb_rejetees == 1, r)
s2.traiter(10, bytes([1, 0x03, 0xE8, 0]))
verifier('sans « immédiat » : enregistré, pas appliqué', s2.actif == 450 and m.valeur == 1000)
s3 = C.SeuilCapteur(800, m)
verifier('... appliqué au redémarrage', s3.actif == 1000)
s3.traiter(10, bytes([1, 0xFF, 0xFF, 1]))
verifier('désactivé : bit 0 jamais posé', s3.actif is None and s3.bit_status(60000) == 0)
s4 = C.SeuilCapteur(800, m)
verifier('désactivé gardé après redémarrage', s4.actif is None and m.valeur == 0xFFFF)

print('Stockage fichier (repli sans NVS)')
with tempfile.TemporaryDirectory() as d:
    chemin = os.path.join(d, 'seuil.txt')
    sf = C.StockageFichier(chemin)
    verifier('fichier absent -> None', sf.lire() is None)
    C.SeuilCapteur(800, sf).traiter(10, C.encoder_commande(620))
    verifier('relu après redémarrage', C.SeuilCapteur(800, C.StockageFichier(chemin)).actif == 620)

print('Lecture du descendant sans blocage (socket simulé)')


class SocketVide:
    def setblocking(self, b): self.bloquant = b
    def recvfrom(self, n): raise OSError(11)          # EAGAIN : rien reçu


class SocketRien(SocketVide):
    def recvfrom(self, n): return (b'', 0)


class SocketMessage(SocketVide):
    def recvfrom(self, n): return (bytes([1, 1, 0xC2, 1]), 10)


verifier('rien reçu (exception) -> None', C.lire_descendant(SocketVide()) is None)
verifier('rien reçu (vide) -> None', C.lire_descendant(SocketRien()) is None)
sock = SocketMessage()
verifier('message reçu -> (10, données)', C.lire_descendant(sock) == (10, bytes([1, 1, 0xC2, 1])))
verifier('socket remis en mode bloquant', sock.bloquant is True)

print('\n%d réussis, %d échecs' % (reussis, echecs))
sys.exit(1 if echecs else 0)
