# config_seuil.py : tâche R6, seuil capteur modifiable à distance (contrat v1.3).
#
# Message descendant (downlink) sur fPort 10, 4 octets big-endian :
#   octet 0     type_cmd  : 0x01 = mise à jour du seuil capteur (autres valeurs rejetées)
#   octets 1-2  valeur    : seuil en mm (0-65534) ; 0xFFFF = désactiver le seuil capteur
#   octet 3     flags_cmd : bit 0 = appliquer immédiatement ; bits 1-7 réservés (ignorés)
# Exemple : 450 mm appliqué tout de suite -> 01 01 C2 01.
#
# Aucune dépendance LoRa : le même fichier tourne sous MicroPython (LoPy4) et
# sous CPython (tests sur PC : python3 test_config_seuil.py).

PORT_CONFIG = 10
TAILLE_CMD = 4
CMD_SEUIL = 0x01
DESACTIVE = 0xFFFF          # valeur du contrat pour « désactiver »
FLAG_IMMEDIAT = 0x01
INVALIDE = 0xFFFF           # water_mm invalide (contrat, trame montante)
BIT_SEUIL_ACTIF = 0x01      # bit 0 de l'octet status (trame montante)

CLE_NVS = 'seuil_mm'        # 15 caractères au plus (NVS Pycom)


class CommandeRejetee(ValueError):
    pass


def encoder_commande(seuil_mm, immediat=True):
    """seuil_mm : entier 0-65534, ou None pour désactiver. Renvoie 4 octets."""
    if seuil_mm is None:
        v = DESACTIVE
    else:
        v = int(seuil_mm)
        if v < 0 or v >= DESACTIVE:
            raise CommandeRejetee('seuil hors plage 0-65534 : %d' % v)
    return bytes([CMD_SEUIL, v >> 8, v & 0xFF, FLAG_IMMEDIAT if immediat else 0])


def decoder_commande(port, data):
    """Vérifie et décode un message descendant.
    Renvoie (seuil_mm ou None si désactivé, immediat). Lève CommandeRejetee sinon."""
    if port != PORT_CONFIG:
        raise CommandeRejetee('port %s, pas %d' % (port, PORT_CONFIG))
    if data is None or len(data) != TAILLE_CMD:
        raise CommandeRejetee('taille %d, pas %d' % (0 if data is None else len(data), TAILLE_CMD))
    if data[0] != CMD_SEUIL:
        raise CommandeRejetee('type_cmd 0x%02X inconnu' % data[0])
    v = (data[1] << 8) | data[2]
    return (None if v == DESACTIVE else v), bool(data[3] & FLAG_IMMEDIAT)


# ---------------- Mémoire non volatile ----------------
# La valeur stockée suit le codage du contrat : 0-65534 = seuil, 0xFFFF = désactivé.
# Rien de stocké = seuil par défaut du firmware.

class StockageMemoire:
    """Pour les tests : simule une mémoire qui survit au « redémarrage »."""
    def __init__(self):
        self.valeur = None
        self.ecritures = 0

    def lire(self):
        return self.valeur

    def ecrire(self, v):
        self.valeur = v
        self.ecritures += 1


class StockageNVS:
    """LoPy4 : NVS Pycom (survit à la veille profonde et au redémarrage)."""
    def __init__(self, cle=CLE_NVS):
        import pycom
        self.pycom = pycom
        self.cle = cle

    def lire(self):
        try:
            return self.pycom.nvs_get(self.cle)   # None ou ValueError si absent selon le firmware
        except Exception:
            return None

    def ecrire(self, v):
        self.pycom.nvs_set(self.cle, v)


class StockageFichier:
    """Repli si la NVS n'est pas disponible : un entier dans un fichier texte."""
    def __init__(self, chemin='/flash/seuil_capteur.txt'):
        self.chemin = chemin

    def lire(self):
        try:
            with open(self.chemin) as f:
                return int(f.read().strip())
        except Exception:
            return None

    def ecrire(self, v):
        with open(self.chemin, 'w') as f:
            f.write(str(v))


def stockage_par_defaut():
    try:
        return StockageNVS()
    except ImportError:
        return StockageFichier()


# ---------------- Seuil capteur ----------------

class SeuilCapteur:
    """Seuil capteur embarqué : valeur appliquée, persistance, bit 0 et traitement du downlink.

    - Au démarrage, la valeur enregistrée (si elle existe) remplace le défaut du firmware.
    - Commande avec « appliquer immédiatement » : enregistrée et appliquée tout de suite.
    - Commande sans ce drapeau : enregistrée, appliquée au prochain redémarrage
      (interprétation de l'équipe B, le contrat ne précise pas ce cas).
    - On n'écrit en mémoire que si la valeur change (usure de la flash).
    """

    def __init__(self, defaut_mm, stockage):
        self.stockage = stockage
        brut = stockage.lire()
        if brut is None:
            self.actif = defaut_mm
            self.enregistre = None
        else:
            self.enregistre = int(brut)
            self.actif = None if self.enregistre == DESACTIVE else self.enregistre
        self.nb_recues = 0
        self.nb_rejetees = 0
        self.derniere_erreur = None

    def depasse(self, water_mm):
        """True si la hauteur atteint ou dépasse le seuil capteur (bit 0 du contrat)."""
        return self.actif is not None and water_mm != INVALIDE and water_mm >= self.actif

    def bit_status(self, water_mm):
        return BIT_SEUIL_ACTIF if self.depasse(water_mm) else 0

    def traiter(self, port, data):
        """Traite un message descendant. Renvoie un texte pour le journal, ou None
        si le message n'est pas pour nous (autre port). Ne lève jamais d'exception."""
        if port != PORT_CONFIG:
            return None
        self.nb_recues += 1
        try:
            seuil, immediat = decoder_commande(port, data)
        except CommandeRejetee as err:
            self.nb_rejetees += 1
            self.derniere_erreur = str(err)
            return 'rejet;' + str(err)
        code = DESACTIVE if seuil is None else seuil
        if code != self.enregistre:
            self.stockage.ecrire(code)
            self.enregistre = code
        if immediat:
            self.actif = seuil
        return 'seuil;%s;%s' % ('desactive' if seuil is None else seuil,
                                'immediat' if immediat else 'au_redemarrage')


def lire_descendant(sock):
    """Lit sans attendre un message descendant déjà reçu par la pile LoRaWAN Pycom.
    Renvoie (port, data) ou None. Ne bloque jamais et ne lève jamais d'exception."""
    try:
        sock.setblocking(False)
        data, port = sock.recvfrom(64)     # Pycom : (octets, fPort) sur un socket LoRa
    except Exception:
        return None
    finally:
        try:
            sock.setblocking(True)
        except Exception:
            pass
    if not data:
        return None
    return port, data
