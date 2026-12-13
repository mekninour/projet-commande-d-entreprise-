"""PCE 92 – M3/M4 – Analyse du gain à partir de la campagne M2 du banc PC.

Lancer depuis la racine du dépôt (après `make -C emulateur`) :
    python3 mesures/analyse/analyse_gain.py            # tableaux Markdown + graphiques PNG
    python3 mesures/analyse/analyse_gain.py --verifier # recalcule la campagne et la compare aux CSV

Entrées (jamais modifiées) :
    emulateur/resultats/m2_NN_defaut.csv   : naïf, fixe 30 min, S4 (L1), S4 v1 réglage « defaut »
    emulateur/resultats/m2_NN_s4-regle.csv : idem, S4 v1 réglage « s4-regle » (présenté le 16/11)
    donnees/scenarios/scenario_NN_*.csv    : durée des scénarios
    mesures/consommation/autonomie.py      : modèle de consommation du L1 (mêmes courants)
Sorties : mesures/analyse/resultats/ (CSV consolidé, tableaux Markdown, graphiques PNG).

Les 4 stratégies comparées :
    naif      1 mesure + 1 trame / 5 min (S0b du L1)
    fixe      1 mesure + 1 trame / 30 min (S0, rythme du contrat d'interface)
    s4        S4 fidèle au L1 (veille 1 trame/h, vigilance 1/15 min, alerte immédiate)
    s4-regle  S4 v1 réglé : 1 trame / 2 h au calme, 1 / 30 min en alerte, envoi si variation ≥ 10 cm
Le nombre d'alertes (trames avec le bit 0 levé) est relu dans la sortie --hex du banc.
"""
import argparse
import csv
import subprocess
import sys
from pathlib import Path

RACINE = Path(__file__).resolve().parents[2]
RES = RACINE / "emulateur" / "resultats"
SCEN = RACINE / "donnees" / "scenarios"
SORTIE = Path(__file__).resolve().parent / "resultats"
BANC = RACINE / "emulateur" / "banc"
sys.path.insert(0, str(RACINE / "mesures" / "consommation"))
import autonomie  # noqa: E402

MODES = ["naif", "fixe", "s4", "s4-regle"]
NOMS = {"naif": "Naïf (5 min)", "fixe": "Fixe 30 min", "s4": "S4 (L1)", "s4-regle": "S4 réglé"}
# Rôle de chaque scénario dans l'analyse (voir donnees/README.md)
CALME = {"07"}            # cours d'eau calme : témoin « aucune alerte »
DEFAILLANT = {"11"}       # niveau ~7 cm avec 36 pics isolés à ~4,5 m : capteur défaillant


def categorie(num):
    return "calme" if num in CALME else "défaillant" if num in DEFAILLANT else "crue"


def lire_campagne():
    """-> {num: {mode: ligne}}"""
    lignes = {}
    for f in sorted(RES.glob("m2_*_defaut.csv")):
        num = f.name[3:5]
        with open(f, encoding="utf-8") as fh:
            for l in csv.DictReader(fh):
                if l["mode"] in ("naif", "fixe", "s4"):
                    lignes.setdefault(num, {})[l["mode"]] = l
        with open(RES / f"m2_{num}_s4-regle.csv", encoding="utf-8") as fh:
            for l in csv.DictReader(fh):
                if l["mode"] == "s4v1":
                    lignes[num]["s4-regle"] = l
    return lignes


def fichier_scenario(num):
    return next(SCEN.glob(f"scenario_{num}_*.csv"))


def duree_jours(num):
    with open(fichier_scenario(num), encoding="utf-8") as fh:
        n = sum(1 for _ in fh) - 1
    return n * 300 / 86400


def trames_alerte(num, mode):
    """Nombre de trames émises avec le bit d'alerte, relu dans la sortie --hex du banc."""
    if not BANC.exists():
        return None
    args = [str(BANC), str(fichier_scenario(num)), "s4v1" if mode == "s4-regle" else mode, "--hex"]
    if mode == "s4-regle":
        args += ["--reglage", "s4-regle"]
    sortie = subprocess.run(args, capture_output=True, text=True, check=True).stderr
    n = 0
    for ligne in sortie.splitlines():
        octets = ligne.split("s ", 1)[1].split() if "s " in ligne else []
        if len(octets) == 12 and int(octets[7], 16) & 1:
            n += 1
    return n


def autonomie_jours(mesures_j, trames_j, sf):
    p = autonomie.choisir(autonomie.lire_releves(), "mesure")
    return p["batterie_utilisable"] / autonomie.par_jour(p, sf, mesures_j, trames_j)


def pct(a, b):
    return f"{(a - b) / b * 100:+.0f} %" if b else "—"


def fmt(x, d=0):
    return f"{x:,.{d}f}".replace(",", " ").replace(".", ",")


def analyser():
    camp = lire_campagne()
    SORTIE.mkdir(exist_ok=True)
    rows = []
    for num, par_mode in sorted(camp.items()):
        j = duree_jours(num)
        for mode in MODES:
            l = par_mode[mode]
            t, m = int(l["trames"]), int(l["mesures"])
            rows.append({
                "scenario": l["scenario"], "num": num, "categorie": categorie(num), "jours": round(j, 2),
                "mode": mode, "trames": t, "octets": int(l["octets"]), "toa_s": float(l["toa_ms"]) / 1000,
                "mesures": m, "retard_alerte_min": (int(l["retard_alerte_s"]) / 60 if l["retard_alerte_s"] else None),
                "trames_alerte": trames_alerte(num, mode),
                "trames_jour": t / j, "mesures_jour": m / j,
            })
    with open(SORTIE / "synthese_m2.csv", "w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)

    def get(num, mode):
        return next(r for r in rows if r["num"] == num and r["mode"] == mode)

    out = []
    p = out.append
    # 1. Tableau par scénario
    p("## 1. Trames émises par scénario (banc PC, SF10)\n")
    p("| Scénario | Rôle | Jours | Naïf | Fixe 30 min | S4 (L1) | S4 réglé | S4 / fixe | S4 réglé / fixe |")
    p("|---|---|---|---|---|---|---|---|---|")
    for num in sorted(camp):
        r = {m: get(num, m) for m in MODES}
        p(f"| {r['naif']['scenario']} | {r['naif']['categorie']} | {fmt(r['naif']['jours'], 1)} | "
          + " | ".join(fmt(r[m]["trames"]) for m in MODES)
          + f" | {pct(r['s4']['trames'], r['fixe']['trames'])} | {pct(r['s4-regle']['trames'], r['fixe']['trames'])} |")

    # 2. Cumuls par catégorie
    p("\n## 2. Cumul par type de situation\n")
    p("| Situation | Mode | Trames | Trames / jour | Mesures / jour | Temps d'antenne (s) | vs naïf | vs fixe 30 min |")
    p("|---|---|---|---|---|---|---|---|")
    cumuls = {}
    for cat in ("crue", "calme", "défaillant", "tous"):
        nums = [n for n in camp if cat == "tous" or categorie(n) == cat]
        jours = sum(get(n, "naif")["jours"] for n in nums)
        for mode in MODES:
            t = sum(get(n, mode)["trames"] for n in nums)
            m = sum(get(n, mode)["mesures"] for n in nums)
            toa = sum(get(n, mode)["toa_s"] for n in nums)
            cumuls[(cat, mode)] = (t, m, toa, jours)
        for mode in MODES:
            t, m, toa, jours = cumuls[(cat, mode)]
            p(f"| {cat} ({len(nums)} scén., {fmt(jours)} j) | {NOMS[mode]} | {fmt(t)} | {fmt(t / jours, 1)} | "
              f"{fmt(m / jours, 1)} | {fmt(toa)} | {pct(t, cumuls[(cat, 'naif')][0])} | {pct(t, cumuls[(cat, 'fixe')][0])} |")

    # 3. Retard d'alerte et fausses alertes
    p("\n## 3. Alerte : retard et trames d'alerte\n")
    p("Retard = temps entre le franchissement du seuil (témoin commun, toutes les mesures à 5 min) "
      "et la première trame portant le bit d'alerte. « — » : aucune trame d'alerte.\n")
    p("| Scénario | Rôle | " + " | ".join(f"{NOMS[m]} retard (min)" for m in MODES) + " | "
      + " | ".join(f"{NOMS[m]} trames d'alerte" for m in MODES) + " |")
    p("|---|---|" + "---|" * (2 * len(MODES)))
    for num in sorted(camp):
        r = {m: get(num, m) for m in MODES}
        ret = [("—" if r[m]["retard_alerte_min"] is None else fmt(r[m]["retard_alerte_min"])) for m in MODES]
        al = [("?" if r[m]["trames_alerte"] is None else fmt(r[m]["trames_alerte"])) for m in MODES]
        p(f"| {r['naif']['scenario']} | {r['naif']['categorie']} | " + " | ".join(ret) + " | " + " | ".join(al) + " |")

    # 4. Autonomie estimée (modèle L1)
    p("\n## 4. Autonomie estimée (modèle du L1, courants des fiches techniques)\n")
    p("Rythmes moyens observés sur le banc, appliqués au modèle `mesures/consommation/autonomie.py` "
      "(batterie, courants et durées du L1 ; aucune mesure réelle de consommation à ce jour).\n")
    p("| Situation | Mode | Mesures / jour | Trames / jour | Autonomie SF10 (j) | Autonomie SF12 (j) |")
    p("|---|---|---|---|---|---|")
    for cat in ("crue", "calme"):
        for mode in MODES:
            t, m, _, jours = cumuls[(cat, mode)]
            p(f"| {cat} | {NOMS[mode]} | {fmt(m / jours)} | {fmt(t / jours)} | "
              f"{fmt(autonomie_jours(m / jours, t / jours, 10))} | {fmt(autonomie_jours(m / jours, t / jours, 12))} |")
    p("\n**Année type** (hypothèse : N jours de crue par an au rythme des 9 crues, le reste au rythme du "
      "scénario calme 07) :\n")
    p("| Jours de crue par an | SF | " + " | ".join(NOMS[m] for m in MODES) + " |")
    p("|---|---|" + "---|" * len(MODES))
    pl1 = autonomie.choisir(autonomie.lire_releves(), "mesure")
    for jc in (10, 30, 60):
        for sf in (10, 12):
            cases = []
            for mode in MODES:
                tc, mc, _, jcrue = cumuls[("crue", mode)]
                tk, mk, _, jcalme = cumuls[("calme", mode)]
                jour = (jc * autonomie.par_jour(pl1, sf, mc / jcrue, tc / jcrue)
                        + (365 - jc) * autonomie.par_jour(pl1, sf, mk / jcalme, tk / jcalme)) / 365
                cases.append(fmt(pl1["batterie_utilisable"] / jour))
            p(f"| {jc} | SF{sf} | " + " | ".join(cases) + " |")
    p("\nRepères du L1 (annexe B) : S4 « jour calme » 96 mesures et 26 trames / jour ; "
      "S4 « jour de crue » 160 mesures et 52 trames / jour ; contrat 48 / 48 ; naïf 288 / 288.")

    # 5. Variante étudiée : S4 du L1 avec 1 trame / 30 min en vigilance et en alerte
    p("\n## 5. Variante étudiée : S4 (L1) avec 1 trame / 30 min en vigilance et en alerte\n")
    p("Simulation avec le portage Python des modes (`emulateur/essai_m2_materiel/firmware/modes_m2.py`, "
      "identique au banc PC sur les 88 lignes), en changeant un seul réglage : `l1_trame_crue_s` = 1 800 s "
      "au lieu de 900 s. L'alerte reste immédiate. **Variante non implémentée dans le firmware.**\n")
    p("| Situation | Trames / jour | Mesures / jour | vs fixe 30 min | Retard d'alerte max | Autonomie SF10 / SF12 (j) |")
    p("|---|---|---|---|---|---|")
    var = variante_s4_30min()
    for cat in ("crue", "calme", "défaillant"):
        t, m, j, rmax = var[cat]
        tf, _, _, jf = cumuls[(cat, "fixe")]
        p(f"| {cat} | {fmt(t / j, 1)} | {fmt(m / j)} | {pct(t / j, tf / jf)} | "
          f"{'—' if rmax is None else fmt(rmax) + ' min'} | "
          f"{fmt(autonomie_jours(m / j, t / j, 10))} / {fmt(autonomie_jours(m / j, t / j, 12))} |")

    (SORTIE / "tableaux.md").write_text("\n".join(out) + "\n", encoding="utf-8")
    print("\n".join(out))
    graphiques(rows, cumuls, camp)


def variante_s4_30min():
    sys.path.insert(0, str(RACINE / "emulateur" / "essai_m2_materiel" / "firmware"))
    import modes_m2 as M
    origine = M.params
    M.params = lambda r="defaut": {**origine(r), "l1_trame_crue_s": 1800}
    res = {}
    try:
        for num in sorted(lire_campagne()):
            with open(fichier_scenario(num), encoding="utf-8") as fh:
                pts = [(int(l[0]), int(l[2])) for l in list(csv.reader(fh, delimiter=";"))[1:]]
            tr, ret, mes, _ = M.rejouer(pts, "s4")
            t, m, j, rmax = res.get(categorie(num), (0, 0, 0.0, None))
            if ret is not None:
                rmax = max(rmax or 0, ret / 60)
            res[categorie(num)] = (t + tr, m + mes, j + duree_jours(num), rmax)
    finally:
        M.params = origine
    return res


COULEURS = {"naif": "#257de0", "fixe": "#f47230", "s4": "#00b894", "s4-regle": "#f2a600"}


def graphiques(rows, cumuls, camp):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    plt.rcParams.update({"font.size": 10, "axes.spines.top": False, "axes.spines.right": False,
                         "axes.edgecolor": "#666666", "axes.labelcolor": "#191919",
                         "xtick.color": "#666666", "ytick.color": "#666666"})

    # G1 : trames par jour, par situation (barres groupées, hors naïf pour l'échelle, naïf en note)
    fig, ax = plt.subplots(figsize=(8, 4.2))
    cats = ["crue", "calme", "défaillant"]
    modes = ["fixe", "s4", "s4-regle"]
    w = 0.26
    for i, mode in enumerate(modes):
        vals = [cumuls[(c, mode)][0] / cumuls[(c, mode)][3] for c in cats]
        xs = [k + (i - 1) * (w + 0.02) for k in range(len(cats))]
        bars = ax.bar(xs, vals, w, color=COULEURS[mode], label=NOMS[mode])
        for x, v in zip(xs, vals):
            ax.text(x, v + 0.6, fmt(v, 1), ha="center", va="bottom", fontsize=8, color="#191919")
    ax.set_xticks(range(len(cats)))
    ax.set_xticklabels(["Crues (9 scénarios)", "Calme (scénario 07)", "Capteur défaillant (11)"])
    ax.set_ylabel("Trames par jour")
    ax.yaxis.grid(True, color="#e6e6e6"); ax.set_axisbelow(True)
    ax.legend(frameon=False, ncol=3, loc="upper right")
    ax.set_title("Trames envoyées par jour selon la stratégie (naïf : 288 / jour, hors échelle)",
                 fontsize=10, loc="left", color="#191919")
    fig.tight_layout(); fig.savefig(SORTIE / "g1_trames_par_jour.png", dpi=150); plt.close(fig)

    # G2 : S4 et S4 réglé par rapport au fixe 30 min, par scénario
    fig, ax = plt.subplots(figsize=(8, 4.2))
    nums = sorted(camp)
    for i, mode in enumerate(["s4", "s4-regle"]):
        vals = []
        for n in nums:
            f = next(r for r in rows if r["num"] == n and r["mode"] == "fixe")["trames"]
            t = next(r for r in rows if r["num"] == n and r["mode"] == mode)["trames"]
            vals.append((t - f) / f * 100)
        xs = [k + (i - 0.5) * 0.4 for k in range(len(nums))]
        ax.bar(xs, vals, 0.38, color=COULEURS[mode], label=NOMS[mode])
    ax.axhline(0, color="#666666", linewidth=1)
    ax.set_xticks(range(len(nums)))
    ax.set_xticklabels([n + ("\ncalme" if n in CALME else "\ndéfaill." if n in DEFAILLANT else "") for n in nums])
    ax.set_ylabel("Écart de trames vs fixe 30 min (%)")
    ax.set_xlabel("Scénario")
    ax.yaxis.grid(True, color="#e6e6e6"); ax.set_axisbelow(True)
    ax.legend(frameon=False, loc="lower left")
    ax.set_title("Au-dessus de 0 : plus de trames que l'envoi fixe ; en dessous : moins",
                 fontsize=10, loc="left", color="#191919")
    fig.tight_layout(); fig.savefig(SORTIE / "g2_ecart_vs_fixe.png", dpi=150); plt.close(fig)

    # G3 : une crue rejouée et les instants d'émission (scénario 03)
    num = "03"
    with open(fichier_scenario(num), encoding="utf-8") as fh:
        data = [l for l in csv.reader(fh, delimiter=";")][1:]
    t_h = [int(l[0]) / 3600 for l in data]
    h = [int(l[2]) / 1000 if int(l[2]) != 65535 else None for l in data]
    fig, (a1, a2) = plt.subplots(2, 1, figsize=(8, 5), sharex=True, gridspec_kw={"height_ratios": [2.2, 1]})
    a1.plot(t_h, h, color="#191919", linewidth=1.5)
    seuil = (min(x for x in h if x is not None) + 0.5)
    a1.axhline(seuil, color="#ec4647", linewidth=1, linestyle="--")
    a1.text(t_h[-1], seuil, " seuil", va="center", ha="left", fontsize=8, color="#191919")
    a1.set_ylabel("Hauteur (m)")
    a1.set_title(f"Scénario {num} : hauteur d'eau et instants d'émission", fontsize=10, loc="left", color="#191919")
    for k, mode in enumerate(["fixe", "s4", "s4-regle"]):
        args = [str(BANC), str(fichier_scenario(num)), "s4v1" if mode == "s4-regle" else mode, "--hex"]
        if mode == "s4-regle":
            args += ["--reglage", "s4-regle"]
        s = subprocess.run(args, capture_output=True, text=True, check=True).stderr
        ts = [int(l.split("t+")[1].split("s")[0]) / 3600 for l in s.splitlines() if "t+" in l]
        a2.plot(ts, [k] * len(ts), "|", color=COULEURS[mode], markersize=9)
    a2.set_yticks([0, 1, 2]); a2.set_yticklabels([NOMS[m] for m in ["fixe", "s4", "s4-regle"]])
    a2.set_ylim(-0.6, 2.6)
    a2.set_xlabel("Heures depuis le début du scénario")
    fig.tight_layout(); fig.savefig(SORTIE / "g3_crue03_emissions.png", dpi=150); plt.close(fig)


def verifier():
    """Recalcule la campagne avec le banc et la compare aux CSV archivés (hors horodatage)."""
    if not BANC.exists():
        print("Compiler d'abord le banc : make -C emulateur"); return False
    ok = True
    for f in sorted(RES.glob("m2_*.csv")):
        num, reglage = f.stem[3:5], f.stem[6:]
        attendu = [l.split(",", 1)[1] for l in f.read_text(encoding="utf-8").splitlines()[1:]]
        s = subprocess.run([str(BANC), str(fichier_scenario(num)), "tous", "--reglage", reglage],
                           capture_output=True, text=True, check=True).stdout
        obtenu = [l.split(",", 1)[1] for l in s.splitlines() if l and not l.startswith("timestamp")]
        same = attendu == obtenu
        ok &= same
        print(f"  {'OK   ' if same else 'ÉCHEC'}  {f.name}")
    print("\nCampagne reproduite à l'identique." if ok else "\nÉcart entre le banc actuel et les CSV archivés.")
    return ok


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    a = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    a.add_argument("--verifier", action="store_true")
    if a.parse_args().verifier:
        sys.exit(0 if verifier() else 1)
    analyser()
