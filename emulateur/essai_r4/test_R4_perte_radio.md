# R4 : test de perte radio

**Objectif** : après une coupure radio, les mesures sont toutes récupérées, sans être prises pour des mesures actuelles.

## Test sur PC (07/12/2026, `main` eb82aa5) : `bash emulateur/essai_r4/tester_pc.sh`
| Cas | Récupérées en retard | Anciennes prises pour actuelles | Résultat |
|---|---|---|---|
| `fixe`, scenario_00, coupure 21600:36000 | 8 / 8 | 0 | Réussi |
| `s4`, scenario_03, coupure 21600:41400 | 3 / 6 | 3 | **Échec** |

Cause de l'échec : une trame rattrapée part avant la première trame actuelle, sans le bit `rattrapage` (0x20)
du contrat v1.3 : la plateforme la prend pour la mesure actuelle. **Corrigé le 13/12** : `banc_r3` et le firmware
d'essai ci-dessous lèvent ce bit sur chaque trame renvoyée (test sans matériel TI6 : 22/22, `tests/sans_materiel/`).
Le firmware ne rattrape en plus qu'après une trame actuelle acquittée.

## Test sur matériel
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
