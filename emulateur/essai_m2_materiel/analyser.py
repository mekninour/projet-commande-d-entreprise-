# Analyse de l'essai M2 matériel : journal console du LoPy4 + journal MQTT du Pi.
# Usage (depuis ce dossier) : python analyser.py journaux/console_lopy4.txt journaux/mqtt_pi.log
import sys, json, re, collections

console, mqtt = sys.argv[1], sys.argv[2]

# --- côté LoPy : trames émises (seq -> t_s, hauteur, bit 0), fin de passage
envoi = collections.defaultdict(dict)       # node -> seq -> (t_s, h, bit0)
info = {}                                   # node -> (extrait, mode, reglage)
fin = {}                                    # node -> (t_franchi, retard, trames, mesures)
for ligne in open(console, encoding="utf-8", errors="replace"):
    l = ligne.strip()[9:]
    c = l.split(";")
    if c[0] == "trame" and len(c) >= 11:
        node = int(c[5]); info[node] = (c[2][7:17], c[3], c[4])
        envoi[node][int(c[9])] = (int(c[6]), int(c[7]), int(c[8]))
    elif c[0] == "fin" and len(c) >= 11:
        node = int(c[5]); info[node] = (c[2][7:17], c[3], c[4])
        fin[node] = (c[6], c[7], int(c[8]), int(c[9]))

# --- côté Pi : mesures décodées, états du moteur
recu = collections.defaultdict(dict)        # node -> seq -> mesure
etats = collections.defaultdict(list)       # node -> [(received_at, etat, hauteur)]
evts = collections.Counter()
for ligne in open(mqtt, encoding="utf-8", errors="replace"):
    m = re.match(r"(\S+) (\S+) (.*)", ligne.strip())
    if not m:
        continue
    topic, corps = m.group(2), m.group(3)
    try:
        d = json.loads(corps)
    except ValueError:
        continue
    if topic.startswith("pce92/mesures/"):
        recu[d["node_id"]][d["seq"]] = d
    elif topic.startswith("pce92/alertes/"):
        etats[d["node_id"]].append((d.get("received_at"), d.get("etat"), d.get("cause")))
    elif topic == "pce92/evenements":
        evts[(d.get("node_id"), d.get("type"))] += 1

print("| Extrait | Mode | Node | Trames émises (PC attendu) | Trames reçues | Perdues | 1re trame bit 0 (t simulé) | Retard bit 0 | 1re alerte moteur « seuil » (t simulé) | Retard moteur | 1re alerte « montée rapide » (t simulé) |")
print("|---|---|---|---|---|---|---|---|---|---|---|")
ATTENDU = {("extrait_08", "naif"): 97, ("extrait_08", "fixe"): 17, ("extrait_08", "s4"): 23, ("extrait_08", "s4v1"): 11,
           ("extrait_04", "naif"): 97, ("extrait_04", "fixe"): 17, ("extrait_04", "s4"): 18, ("extrait_04", "s4v1"): 13}
mn = lambda s: "%d min" % (s // 60) if s is not None else "—"
for node in sorted(info, key=lambda n: (info[n][0] != "extrait_08", n)):
    ext, mode, reg = info[node]
    e = envoi[node]; r = recu[node]
    t_fr = int(fin[node][0]) if node in fin and fin[node][0] else None
    bit = [e[s][0] for s in sorted(e) if s in r and r[s].get("alert")]
    t_bit = bit[0] if bit else None
    # 1re trame reçue dont le moteur a publié l'état "alerte" : relier par received_at
    seq_par_instant = {r[s]["received_at"]: s for s in r}
    t_mot = None
    t_rap = None
    for instant, etat, cause in etats[node]:
        if etat != "alerte" or instant not in seq_par_instant:
            continue
        t = e.get(seq_par_instant[instant], (None,))[0]
        if cause == "seuil" and t_mot is None:
            t_mot = t
        if cause == "montee_rapide" and t_rap is None:
            t_rap = t
    ret = lambda t: mn(t - t_fr) if (t is not None and t_fr is not None) else "—"
    nom = ext.replace("extrait_", "crue ")
    print("| %s | %s%s | %d | %d (%d) | %d | %d | %s | %s | %s | %s | %s |" % (
        nom, mode, " " + reg if mode == "s4v1" else "", node, len(e), ATTENDU.get((ext, mode), 0), len(r),
        len(set(e) - set(r)), mn(t_bit), ret(t_bit), mn(t_mot), ret(t_mot), mn(t_rap)))
print()
print("Franchissement du seuil (témoin, toutes mesures) : t = %s." % ", ".join(
    sorted({"%s %s" % (info[n][0], mn(int(fin[n][0]))) for n in fin if fin[n][0]})))
if evts:
    print("Événements S2/moteur :", dict(evts))
