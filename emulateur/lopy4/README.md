# Émulateur sur carte : LoPy4

Le nœud capteur est émulé sur une carte **Pycom LoPy4** (microcontrôleur ESP32 et radio LoRa SX1276, EU868), programmée en **MicroPython**. Elle a remplacé le portage C++ prévu au départ sur une carte ESP32 nue : la logique des modes reste celle du banc PC (`../src/modes.cpp`), portée ligne à ligne en Python.

Il n'y a pas de firmware unique : chaque essai a son programme, rangé avec ses journaux pour garder les preuves au même endroit. Ce fichier sert d'index.

## Les programmes

| Programme | Rôle | Essai et résultats |
|---|---|---|
| [`../essai_m2_materiel/firmware/modes_m2.py`](../essai_m2_materiel/firmware/modes_m2.py) | **Les 4 modes d'émission** (naïf, fixe, S4 du L1, S4 v1), sans radio. Tourne aussi sous CPython : vérifié identique au banc PC sur les 88 cas de la campagne M2 | — |
| [`../essai_m2_materiel/firmware/main_m2.py`](../essai_m2_materiel/firmware/main_m2.py) | **Programme de référence** : join OTAA, rejeu accéléré d'extraits de crue dans chaque mode, trame de 12 octets, journal | [Essai M2](../essai_m2_materiel/README.md) |
| [`../../passerelle/resilience/essai_R2_coupure_internet/main_r2.py`](../../passerelle/resilience/essai_R2_coupure_internet/main_r2.py) | `main_m2.py` réduit à un passage (S4 v1, crue 08) | [Essai R2](../../passerelle/resilience/essai_R2_coupure_internet/README.md) |
| [`../../passerelle/resilience/essai_R2_coupure_internet/rattrapage/main_r2_rattrapage.py`](../../passerelle/resilience/essai_R2_coupure_internet/rattrapage/main_r2_rattrapage.py) | idem en mode naïf, nœud 77 | [R2, rattrapage](../../passerelle/resilience/essai_R2_coupure_internet/rattrapage/README.md) |
| [`../../passerelle/resilience/essai_R5_coupure_courant/main_r5.py`](../../passerelle/resilience/essai_R5_coupure_courant/main_r5.py) | idem en mode naïf, nœud 76 | [Essai R5](../../passerelle/resilience/essai_R5_coupure_courant/README.md) |
| [`../../mesures/consommation/lopy4/mesure_conso.py`](../../mesures/consommation/lopy4/mesure_conso.py) | place la carte dans un état à la fois pour mesurer le courant (M5) | [Protocole M5](../../mesures/consommation/README.md) (mesures pas encore faites) |
| [`../essai_r4/lopy4/main_r4.py`](../essai_r4/lopy4/main_r4.py) | **R4** : trames confirmées, tampon R3 si pas d'acquittement, rattrapage avec le bit 0x40 (v1.5), `node_id` 78 | [Essai R4](../essai_r4/test_R4_perte_radio.md) (à faire) |
| [`../r6_seuil_distance/firmware/main_r6.py`](../r6_seuil_distance/firmware/main_r6.py) | **R6** : seuil du capteur reçu par message descendant (fPort 10), `node_id` 60 | [R6](../r6_seuil_distance/README.md) |
| [`secrets.example.py`](secrets.example.py) | modèle des clés OTAA | — |

## Mettre un programme sur la carte

1. Créer le device dans ChirpStack (OTAA, EU868) et copier `secrets.example.py` en `secrets.py` avec son JoinEUI et son AppKey. **`secrets.py` ne va jamais dans Git** (il est dans `.gitignore`).
2. Brancher le LoPy4 (sur sa carte d'extension) en USB et copier dans `/flash`, avec Pymakr (VS Code) ou par FTP : `modes_m2.py`, le programme choisi, les extraits CSV qu'il lit et `secrets.py`.
3. Lancer depuis la console : `exec(open('/flash/main_m2.py').read())`, ou copier le programme en `/flash/main.py` pour qu'il démarre seul à la mise sous tension.
4. Ajouter dans `plateforme/config/seuils.csv` (sur le Pi) une ligne pour chaque `node_id` utilisé, avec le seuil de l'extrait. Les `node_id` 101 à 111 y sont déjà, un par crue de `donnees/scenarios/`.

## Pièges connus

- **Firmware Pycom 1.18 :** `time.ticks_diff(ancien, nouveau)` prend ses arguments dans l'ordre inverse du MicroPython actuel. Avec le mauvais ordre, les pauses s'allongent sans fin (incident du premier essai M2). Les programmes du dépôt sont corrigés.
- **Carte qui ne répond plus :** maintenir le bouton **SAFE BOOT** de la carte d'extension en branchant l'USB : la carte démarre sans lancer `main.py`.
- **Accélération ×37,5 :** le moteur d'alerte calcule la vitesse de montée avec l'heure de réception réelle. En rejeu accéléré, il lève des alertes « montée rapide » trop tôt : ce n'est pas un défaut des modes.
- **Règle des 1 % de temps d'émission (EU868) :** en SF7, au moins 6,2 s entre deux trames ; c'est ce qui fixe le facteur d'accélération.

## Ce qui reste à faire sur la carte

| Point | État |
|---|---|
| Tampon côté nœud (R3) | fait et testé sur le banc PC seulement (`../src/rattrapage_r3.cpp`) |
| Perte radio sur la carte (R4) | programme prêt ([`../essai_r4/lopy4/main_r4.py`](../essai_r4/lopy4/main_r4.py)), testé sur PC avec une radio simulée ; essai sur la carte à faire |
| Consommation réelle (M5) | protocole et programme prêts, mesures pas faites |
| Changement du seuil par message descendant (R6) | programme prêt ([`../r6_seuil_distance/`](../r6_seuil_distance/README.md)), testé sur PC ; essai sur la carte à faire |
| Un firmware unique « production » (cycle réel, sommeil profond, vraie sonde) | hors périmètre : c'est le nœud de Brest |
