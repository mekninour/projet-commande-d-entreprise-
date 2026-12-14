# E3 · Jeux de données Vigicrues — format des scénarios

## Format (figé, v1.0)

| Élément        | Valeur |
|----------------|--------|
| Fichier        | CSV, UTF-8, fins de ligne LF |
| Séparateur     | `;` |
| En-tête        | une ligne : `t_s;date_utc;hauteur_mm` |
| `t_s`          | secondes depuis le début du scénario, entier, commence à 0 |
| `date_utc`     | ISO 8601 UTC : `AAAA-MM-JJTHH:MM:SSZ` |
| `hauteur_mm`   | hauteur d'eau en mm, entier (0 à 65534) |
| Mesure invalide| `hauteur_mm = 65535` (= `MESURE_INVALIDE` 0xFFFF de `mesure.h`) |
| Pas de temps   | **5 min (300 s), régulier** : `t_s` augmente toujours de 300 |
| Nom            | `scenario_NN_<code_station>.csv` |
| Source         | Vigicrues (Hub'Eau / Hydroportail), grandeur H |

Exemple :

```
t_s;date_utc;hauteur_mm
0;2026-10-29T00:00:00Z;651
300;2026-10-29T00:05:00Z;647
```

## Règles de nettoyage

1. Tri chronologique, doublons supprimés (la dernière valeur est gardée).
2. Recalage sur une grille régulière de 5 min.
3. Trou de 30 min ou moins : interpolation linéaire.
4. Trou de plus de 30 min : lignes conservées avec `hauteur_mm = 65535` (invalide).
   La grille reste donc toujours régulière et le rejeu reçoit les trous.
5. Hauteur négative (sous le zéro de l'échelle) : ramenée à 0, car `uint16_t`.

## Fichiers

| Fichier | Période (UTC) | Mesures (5 min) | Min (mm) | Max (mm) | Mesures invalides | `node_id` de démonstration et seuil dans `seuils.csv` |
|---|---|---|---|---|---|---|
| `scenario_00_SIMULE.csv` | 2026-10-29 00:00 → 23:55 | 288 | 647 | 1 851 | 0 | crue simulée de 24 h, sans trou (test) |
| `scenario_00b_SIMULE_trous.csv` | 2026-10-29 00:00 → 23:55 | 288 | 647 | 1 851 | 16 | même crue, 1 petit trou interpolé et 16 mesures invalides (test) |
| `scenario_01_V718401501.csv` | 2026-11-03 → 2026-11-09 | 1 729 | 754 | 5 415 | 0 | 101 : 1 254 mm |
| `scenario_02_V717000901.csv` | 2026-11-03 → 2026-11-09 | 1 729 | 10 | 5 690 | 0 | 102 : 510 mm |
| `scenario_03_Y346400501.csv` | 2026-11-03 → 2026-11-09 | 1 729 | 1 492 | 6 998 | 0 | 103 : 1 992 mm |
| `scenario_04_Y344402001.csv` | 2026-11-03 → 2026-11-09 | 1 729 | 237 | 5 122 | 0 | 104 : 737 mm |
| `scenario_05_V546401503.csv` | 2026-11-03 → 2026-11-09 | 1 729 | 422 | 4 988 | 0 | 105 : 922 mm |
| `scenario_06_Y812000101.csv` | 2026-11-09 → 2026-11-15 | 1 729 | 665 | 5 899 | 0 | 106 : 1 165 mm |
| `scenario_07_Y152401001.csv` | 2026-11-15 → 2026-11-25 | 2 881 | 206 | 222 | 0 | 107 : 706 mm. **Cours d'eau calme (16 mm d'amplitude) : sert de témoin « aucune alerte »** |
| `scenario_08_Y460402201.csv` | 2026-11-09 → 2026-11-15 | 1 729 | 196 | 1 008 | 0 | 108 : 696 mm |
| `scenario_09_Y931000101.csv` | 2026-11-03 → 2026-11-09 | 1 729 | 555 | 2 068 | 0 | 109 : 1 055 mm |
| `scenario_10_K138301001.csv` | 2026-11-18 → 2026-11-26 09:00 | 2 413 | 484 | 1 780 | 0 | 110 : 984 mm |
| `scenario_11_V362000101.csv` | 2026-11-12 → 2026-11-18 23:50 | 2 015 | 70 | 4 503 | 39 | 111 : 570 mm. **Capteur défaillant, pas une vraie crue** : la hauteur saute sans cesse entre environ 70 et 4 500 mm, avec 39 mesures invalides. Sert de test « capteur défaillant » (fausses alertes) |
| `preparer_scenarios.py` | outil de téléchargement, nettoyage et validation | | | | | |

Les scénarios 01 à 10 sont de vrais épisodes de crue Vigicrues ; le scénario 11 vient aussi de Vigicrues, mais d'un capteur défaillant (Hub'Eau, grandeur H, pas de 5 min), désignés par le code de la station. Les commandes de téléchargement et de nettoyage sont ci-dessous ; les scénarios 06 à 11 ont été ajoutés après les cinq premiers (novembre 2026).

**Seuils.** Faute de seuil officiel par station, le banc PC et `seuils.csv` prennent le même seuil de démonstration : **plus basse hauteur du scénario + 500 mm**. Ce n'est pas une référence hydrologique : OPALimpact fixera les vrais seuils par site (voir `plateforme/config/PARAMETRES.md`). Les `node_id` 101 à 111 servent à rejouer un scénario sur la chaîne réelle avec son seuil ; le `node_id` 1 est la carte du banc (« Carte LoPy4 du banc »). Les capteurs fictifs 1 à 9 de l'injecteur (300 mm) n'ont plus de ligne dans `seuils.csv` : le test de la chaîne sur PC utilise son propre fichier, `tests/sans_materiel/chaine_pc/seuils_test.csv`.

## Produire les scénarios 01 à 05 (commande d'origine)

Crues de début novembre 2026 (vigilance orange en Corse, Gard, Hérault).
Hub'Eau ne garde que 30 jours : cette commande ne redonne plus les mêmes données aujourd'hui.

```bash
pip install requests
python preparer_scenarios.py chercher 2A 2B 30 34 \
       --debut 2026-11-03T00:00 --fin 2026-11-09T00:00 --creer 5
```

L'outil parcourt les stations de ces départements, garde celles au pas de 5 min,
classe les plus fortes montées et écrit `scenario_01..05_<station>.csv`, validés.

## Autres commandes

```bash
pip install requests
# a) ~30 derniers jours depuis Hub'Eau
python preparer_scenarios.py hubeau J712001001
# b) ou un export d'une crue passée téléchargé sur Hydroportail (hauteurs instantanées)
python preparer_scenarios.py nettoyer brut.csv scenario_01_J712001001.csv \
       --debut 2026-01-10T00:00 --fin 2026-01-14T00:00 --unite mm
# c) vérification de tous les scénarios
python preparer_scenarios.py valider scenario_*.csv
```

Options de `nettoyer` : `--unite mm|cm|m` (unité du fichier brut),
`--heure-locale` si les dates du brut sont en heure française.
