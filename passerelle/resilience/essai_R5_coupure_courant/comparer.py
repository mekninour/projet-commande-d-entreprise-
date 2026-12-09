# Bilan de l'essai R5 : trames émises (console du LoPy4) contre mesures en base (export SQLite).
# Usage : python comparer.py journaux/console_lopy4.txt journaux/mesures_avant.csv journaux/mesures_apres.csv
import csv, sys
console, avant, apres = sys.argv[1:4]
emis = {}
for l in open(console, encoding="utf-8", errors="replace"):
    c = l.strip()[9:].split(";")
    if c[0] == "trame" and len(c) >= 11:
        emis[int(c[9])] = l[:8]                       # seq -> heure d'émission (Paris)
lignes_av = list(csv.DictReader(open(avant, encoding="utf-8")))
lignes_ap = list(csv.DictReader(open(apres, encoding="utf-8")))
ap_par_id = {r["id"]: r for r in lignes_ap}
manquantes = [r["id"] for r in lignes_av if ap_par_id.get(r["id"]) != r]
print("Lignes d'avant l'essai :", len(lignes_av), "| absentes ou modifiées après :", len(manquantes))
recu = {int(r["seq"]): r for r in lignes_ap if r["node_id"] == "76"}
perdu = sorted(set(emis) - set(recu))
print("Trames émises :", len(emis), "| reçues en base :", len(recu), "| perdues :", len(perdu))
if perdu:
    print("Seq perdues :", perdu[0], "à", perdu[-1], "(émises de", emis[perdu[0]], "à", emis[perdu[-1]], ", heure de Paris)")
    suiv = recu[perdu[-1] + 1]
    print("Première trame après la reprise : seq", perdu[-1] + 1, "lost_before =", suiv["lost_before"])
desordre = [(int(a["id"]), int(b["id"])) for a, b in zip(lignes_ap, lignes_ap[1:]) if b["received_at"] < a["received_at"]]
print("Lignes dont received_at recule par rapport à la précédente :", desordre)
