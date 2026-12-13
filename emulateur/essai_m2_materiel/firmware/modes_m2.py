# modes_m2.py : modes d'émission de l'émulateur (naif, fixe, s4, s4v1) pour le LoPy4.
# Portage ligne à ligne de emulateur/src/modes.cpp et du témoin d'alerte de
# emulateur/test/banc_pc.cpp (dépôt projet-commande-d-entreprise-), pour l'essai
# M2 sur le matériel. Aucune dépendance LoRa : le même fichier tourne sous
# MicroPython (LoPy4) et sous CPython (comparaison avec le banc PC).

INVALIDE = 0xFFFF
PAS_MESURE_S = 300

VEILLE, VIGILANCE, ALERTE = 0, 1, 2
NOMS_ETAT = ('veille', 'vigilance', 'alerte')


def params(reglage='defaut'):
    p = {
        'periode_fixe_s': 1800,
        'seuil_alerte_mm': 0,          # 0 = seuil relatif : base + marge
        's4_marge_alerte_mm': 500,
        's4_hysteresis_mm': 50,
        's4_muet_apres_s': 1800,
        'l1_mesure_veille_s': 900,
        'l1_trame_veille_s': 3600,
        'l1_mesure_crue_s': 300,
        'l1_trame_crue_s': 900,
        'l1_marge_vigilance_mm': 250,
        'l1_montee_rapide_mm_h': 200,
        'l1_saut_max_mm': 1500,
        's4_periode_calme_s': 3600,
        's4_periode_alerte_s': 900,
        's4_delta_mm': 50,
    }
    if reglage == 's4-regle':          # réglage présenté au client le 16/11 (s4v1)
        p['s4_periode_calme_s'] = 7200
        p['s4_periode_alerte_s'] = 1800
        p['s4_delta_mm'] = 100
    elif reglage == 'r3':
        p['s4_periode_calme_s'] = 3600
        p['s4_periode_alerte_s'] = 900
        p['s4_delta_mm'] = 100
    elif reglage != 'defaut':
        raise ValueError('réglage inconnu : ' + reglage)
    return p


class Etat:
    def __init__(self, mode, p):
        self.mode = mode
        self.p = p
        self.deja_emis = False
        self.t_dernier_envoi = 0
        self.h_dernier_envoi = 0
        self.nb_emissions = 0
        self.deja_mesure = False
        self.t_derniere_mesure = 0
        self.nb_mesures = 0
        self.nb_aberrantes = 0
        self.en_alerte = False
        self.etat_s4 = VEILLE
        self.niveau_base = INVALIDE
        self.a_eu_valide = False
        self.t_derniere_valide = 0
        self.h_derniere_valide = 0
        self.muet_signale = False


def _seuil(e):
    p = e.p
    return p['seuil_alerte_mm'] if p['seuil_alerte_mm'] else e.niveau_base + p['s4_marge_alerte_mm']


def _mesure_due(t, e, pas):
    if e.deja_mesure and t - e.t_derniere_mesure < pas:
        return False
    e.deja_mesure = True
    e.t_derniere_mesure = t
    e.nb_mesures += 1
    return True


def _invalide(t, e):
    if e.a_eu_valide and not e.muet_signale and t - e.t_derniere_valide >= e.p['s4_muet_apres_s']:
        e.muet_signale = True
        return True
    return False


def _naif(t, h, e):
    _mesure_due(t, e, PAS_MESURE_S)
    return h != INVALIDE


def _fixe(t, h, e):
    if e.deja_emis and t - e.t_dernier_envoi < e.p['periode_fixe_s']:
        return False
    e.nb_mesures += 1
    e.deja_mesure = True
    e.t_derniere_mesure = t
    return h != INVALIDE


def _s4(t, h, e):
    p = e.p
    pas = p['l1_mesure_veille_s'] if e.etat_s4 == VEILLE else p['l1_mesure_crue_s']
    if not _mesure_due(t, e, pas):
        return False
    if h == INVALIDE:
        return _invalide(t, e)
    if e.a_eu_valide and abs(h - e.h_derniere_valide) > p['l1_saut_max_mm']:
        e.nb_aberrantes += 1
        return False
    retour = e.muet_signale
    e.muet_signale = False
    montee = False
    if e.a_eu_valide and t > e.t_derniere_valide:
        dh = h - e.h_derniere_valide
        if dh > 0 and dh * 3600 >= p['l1_montee_rapide_mm_h'] * (t - e.t_derniere_valide):
            montee = True
    e.a_eu_valide = True
    e.t_derniere_valide = t
    e.h_derniere_valide = h
    if h < e.niveau_base:
        e.niveau_base = h
    seuil = _seuil(e)
    seuil_bas = seuil - p['l1_marge_vigilance_mm'] if seuil > p['l1_marge_vigilance_mm'] else 0
    hyst = p['s4_hysteresis_mm']
    avant = e.etat_s4
    if h >= seuil:
        apres = ALERTE
    elif avant == ALERTE and h + hyst >= seuil:
        apres = ALERTE
    elif h >= seuil_bas or montee:
        apres = VIGILANCE
    elif avant != VEILLE and h + hyst >= seuil_bas:
        apres = VIGILANCE
    else:
        apres = VEILLE
    e.etat_s4 = apres
    e.en_alerte = apres == ALERTE
    entree = apres == ALERTE and avant != ALERTE
    sortie = avant == ALERTE and apres != ALERTE
    periode = p['l1_trame_veille_s'] if apres == VEILLE else p['l1_trame_crue_s']
    return (not e.deja_emis) or retour or entree or sortie or t - e.t_dernier_envoi >= periode


def _s4v1(t, h, e):
    p = e.p
    _mesure_due(t, e, PAS_MESURE_S)
    if h == INVALIDE:
        return _invalide(t, e)
    retour = e.muet_signale
    e.muet_signale = False
    e.a_eu_valide = True
    e.t_derniere_valide = t
    e.h_derniere_valide = h
    if h < e.niveau_base:
        e.niveau_base = h
    seuil = _seuil(e)
    avant = e.en_alerte
    if not e.en_alerte and h >= seuil:
        e.en_alerte = True
    elif e.en_alerte and h + p['s4_hysteresis_mm'] < seuil:
        e.en_alerte = False
    periode = p['s4_periode_alerte_s'] if e.en_alerte else p['s4_periode_calme_s']
    return ((not e.deja_emis) or retour or e.en_alerte != avant
            or abs(h - e.h_dernier_envoi) >= p['s4_delta_mm']
            or t - e.t_dernier_envoi >= periode)


_DECIDER = {'naif': _naif, 'fixe': _fixe, 's4': _s4, 's4v1': _s4v1}


def decider(t, h, e):
    return _DECIDER[e.mode](t, h, e)


def confirmer(t, h, e):
    e.deja_emis = True
    e.t_dernier_envoi = t
    if h != INVALIDE:
        e.h_dernier_envoi = h
    e.nb_emissions += 1


def periode_min(e):
    p = e.p
    if e.mode == 'naif':
        m = PAS_MESURE_S // 60
    elif e.mode == 'fixe':
        m = p['periode_fixe_s'] // 60
    elif e.mode == 's4':
        m = (p['l1_trame_veille_s'] if e.etat_s4 == VEILLE else p['l1_trame_crue_s']) // 60
    else:
        m = (p['s4_periode_alerte_s'] if e.en_alerte else p['s4_periode_calme_s']) // 60
    return min(max(m, 1), 254)


class Temoin:
    """Témoin d'alerte du banc PC : voit toutes les mesures, sert de référence."""
    def __init__(self, p):
        self.p = p
        self.base = INVALIDE
        self.en_alerte = False

    def voir(self, h):
        if h == INVALIDE:
            return
        if h < self.base:
            self.base = h
        p = self.p
        seuil = p['seuil_alerte_mm'] if p['seuil_alerte_mm'] else self.base + p['s4_marge_alerte_mm']
        if not self.en_alerte and h >= seuil:
            self.en_alerte = True
        elif self.en_alerte and h + p['s4_hysteresis_mm'] < seuil:
            self.en_alerte = False


def rejouer(points, mode, reglage='defaut', emettre=None):
    """Rejoue (t_s, h) ; emettre(t, h, alerte, next_min) envoie la trame.
    Renvoie trames, retard_alerte_s (None si le seuil n'est jamais franchi
    ou si le mode ne lève jamais l'alerte), mesures, t_franchi."""
    p = params(reglage)
    e = Etat(mode, p)
    tem = Temoin(p)
    t_franchi = None
    retard = None
    trames = 0
    for t, h in points:
        avant = tem.en_alerte
        tem.voir(h)
        if tem.en_alerte and not avant and t_franchi is None:
            t_franchi = t
        if not decider(t, h, e):
            continue
        alerte = e.en_alerte if mode in ('s4', 's4v1') else tem.en_alerte
        if emettre is not None:
            emettre(t, h, alerte, periode_min(e))
        confirmer(t, h, e)
        trames += 1
        if alerte and t_franchi is not None and retard is None:
            retard = t - t_franchi
    return trames, retard, e.nb_mesures, t_franchi
