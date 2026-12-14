# R4 : test de perte radio

**Objectif** : après une coupure radio, les mesures sont toutes récupérées, sans être prises pour des mesures actuelles.

## Test sur PC (07/12/2026, `main` eb82aa5) : `bash emulateur/essai_r4/tester_pc.sh`
| Cas | Récupérées en retard | Anciennes prises pour actuelles | Résultat |
|---|---|---|---|
| `fixe`, scenario_00, coupure 21600:36000 | 8 / 8 | 0 | Réussi |
| `s4`, scenario_03, coupure 21600:41400 | 3 / 6 | 3 | **Échec** |

Cause de l'échec : une trame rattrapée part avant la première trame actuelle, sans le bit `rattrapage` (0x20 à l’époque, 0x40 depuis le contrat v1.5)
du contrat v1.3 : la plateforme la prend pour la mesure actuelle. **Corrigé le 13/12** : `banc_r3` et le firmware
d'essai ci-dessous lèvent ce bit sur chaque trame renvoyée (test sans matériel TI6 : 22/22, `tests/sans_materiel/`).
Le firmware ne rattrape en plus qu'après une trame actuelle acquittée.

## Test sur matériel, avec le LoPy4 (recommandé)
**Matériel** : Pi + RAK, LoPy4 sur sa carte d'extension, **antennes branchées**, plateforme installée.
**Programme** : [`lopy4/main_r4.py`](lopy4/main_r4.py), `node_id` 1, celui de la carte du banc dans `seuils.csv` (« Carte LoPy4 du banc »). C'est la chaîne LoPy4 déjà validée par R2 et R5.
Trames confirmées : sans acquittement, la mesure part dans le tampon ; après une trame actuelle acquittée, une ancienne mesure est renvoyée par minute, avec son `seq` d'origine et le bit 0x20.
Testé sur PC avec une radio simulée (`python3 lopy4/test_main_r4_simule.py`, aussi dans `tests/sans_materiel/lancer_tests.sh`, TU11) : 10 trames perdues, 10 rattrapées dans l'ordre. **L'acquittement réel n'a jamais été essayé sur la carte** : vérifier dès les premières lignes que `ACQUITTE` s'affiche.

1. Le device de la carte existe déjà dans ChirpStack (`lopy4-test`), copier `main_r4.py` en `/flash/main.py` avec `secrets.py`, ouvrir la console (enregistrer le journal), attendre 5 lignes `ACQUITTE`.
2. Couper la réception : arrêter le packet forwarder sur le Pi. **Ne jamais retirer une antenne.**
3. Attendre 10 min : lignes `NON_ACQUITTE`, `tampon` augmente. Ne pas redémarrer la carte.
4. Relancer le packet forwarder.
5. Attendre `tampon=0` (environ 10 min).
6. Récupérer `/flash/r4_journal.csv` ; captures : vue technique (événements « reçue en retard »), console.

## Test sur matériel, avec l'ESP32 (variante)
**Matériel** : Pi + RAK et ESP32, **antennes branchées**, plateforme installée.
**Firmware** : `emulateur/essai_r4/firmware` (PlatformIO), avec `emulateur/include/secrets.h` rempli. Non compilé à ce jour.

1. Flasher, ouvrir le moniteur série (enregistrer le journal), attendre 5 lignes `ACQUITTE`.
2. Couper la réception : arrêter le packet forwarder sur le Pi. **Ne jamais retirer une antenne.**
3. Attendre 10 min : lignes `NON_ACQUITTE`, `tampon` augmente. Ne pas redémarrer l'ESP32.
4. Relancer le packet forwarder.
5. Attendre `tampon=0` (environ 15 min).
6. Captures : vue technique (événements « reçue en retard »), journal série.

**Attendu** : autant d'événements `trame_en_retard` que de trames perdues ; la courbe actuelle ne revient pas en arrière.

## Résultat obtenu
| Date | Testeur | Durée coupure | Perdues | Récupérées | Réussi / échoué | Remarques |
|---|---|---|---|---|---|---|
| | | | | | | |

## Limites
- Perte détectée par uplink confirmé : chaque trame demande une réponse (coût en énergie et en temps d'antenne passerelle,
  différent des hypothèses de mesure du gain). À arbitrer pour le produit.
- Tampon en mémoire vive (64 mesures), perdu si le nœud redémarre.
