# Tests sans matériel

Tout ce qui se vérifie sans carte, sans passerelle et sans Raspberry Pi. Résultats et anomalies : [`docs/tests/cahier_de_tests.md`](../../docs/tests/cahier_de_tests.md).

```bash
sh tests/sans_materiel/lancer_tests.sh            # 15 suites, ~1 min
sh tests/sans_materiel/lancer_tests.sh --chaine   # + chaîne complète sur PC, ~3 min
```

| Fichier | Ce qu'il vérifie |
|---|---|
| `lancer_tests.sh` | lance les tests existants du dépôt (TU1 à TU9) et ceux de ce dossier (TI1 à TI6), écrit `resultats/resume.txt` |
| `test_parite_lopy4.py` | le code de la carte LoPy4 (`modes_m2.py`) donne les mêmes résultats que le banc PC sur les 88 lignes de la campagne M2 |
| `test_trames_banc_decodeur.js` | toutes les trames du banc sur les 11 crues sont relues correctement par le décodeur ChirpStack |
| `test_r3_coupure_radio.py` | R3 : pendant une coupure radio de 5 h 30, le nœud garde ses mesures et les renvoie toutes |
| `test_r4_noeud_s2.js` | R3 de bout en bout : les mesures rattrapées par le nœud passent dans S2 sans être prises pour des mesures actuelles (`--bit-rattrapage` : simule la correction) |
| `test_alertes_11_crues.py` | le moteur d'alerte du Pi sur les 11 crues, dans les 4 modes : alerte détectée, retard, fausses alertes |
| `chaine_pc/lancer_chaine_pc.sh` | injecteur → Mosquitto → Node-RED (flux du Pi) → moteur → relais OPAL → faux OPAL, puis coupure du serveur OPAL |
| `chaine_pc/verifier_chaine_pc.py` | les 14 contrôles automatiques de la chaîne sur PC |

Ces scripts ne modifient aucun fichier du dépôt en dehors de `tests/sans_materiel/resultats/` et `mesures/analyse/resultats/`.
