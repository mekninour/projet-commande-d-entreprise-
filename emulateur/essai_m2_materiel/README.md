# Essai M2 sur le matériel : 4 modes rejoués sur le LoPy4

**Date :** 09/12/2026, 18 h 38 – 20 h 25 (heure de Paris).
**Chaîne :** LoPy4 (EU868, SF7) → passerelle RAK5146 → ChirpStack v4 → Node-RED (S2, décodeur v1.3) → moteur d'alerte, sur le Pi du banc.

But (demande de Mathéo) : après la campagne PC (`../resultats/m2_*.csv`), rejouer sur le vrai matériel un extrait court de crue réelle, dans chaque mode. On observe le nombre de trames, si l'alerte est détectée et avec quel retard, pour corroborer le PC.

## Protocole

| Élément | Choix |
|---|---|
| Extraits | crues **08** et **04** du dépôt (`donnees/scenarios/`) : 8 h de données (97 mesures), de 6 h avant à 2 h après le premier franchissement du seuil, temps remis à 0 |
| Seuil | celui du banc PC : plus bas niveau vu + 500 mm (766 mm sur la crue 08, 800 mm sur la crue 04), franchi à t = 370 min dans les deux extraits |
| Modes | naïf, fixe, S4 fidèle au L1 (réglage par défaut), S4 v1 avec le réglage `s4-regle` (2 h / 30 min / 100 mm) |
| Accélération | ×37,5 : 5 min simulées = 8 s réelles (temps d'émission SF7 ≈ 62 ms, reste sous 1 %) |
| Séparation | un `node_id` par passage : 71 à 74 (crue 08), 51 à 54 (crue 04) ; les 8 seuils ajoutés à `seuils.csv` le temps de l'essai, puis retirés |
| Mesures | côté LoPy : journal console horodaté ; côté Pi : `mosquitto_sub` sur `pce92/mesures/#`, `pce92/alertes/#`, `pce92/evenements` |

`firmware/modes_m2.py` est un portage ligne à ligne de `src/modes.cpp` et du témoin d'alerte de `test/banc_pc.cpp`. Avant l'essai, il a été rejoué sur PC (CPython) contre les 88 lignes de la campagne M2 (11 scénarios × 2 réglages × 4 modes) : trames, retard d'alerte et mesures identiques sur les 88. Les 8 passages ont aussi été recalculés sur la carte elle-même, sans radio, avant l'émission.

## Résultats

Sortie de `python analyser.py journaux/console_lopy4.txt journaux/mqtt_pi.log` :

| Extrait | Mode | Node | Trames émises (PC attendu) | Trames reçues | Perdues | 1re trame bit 0 (t simulé) | Retard bit 0 | 1re alerte moteur « seuil » (t simulé) | Retard moteur | 1re alerte « montée rapide » (t simulé) |
|---|---|---|---|---|---|---|---|---|---|---|
| crue 08 | naif | 71 | 97 (97) | 96 | 1 | 370 min | 0 min | 365 min | -5 min | 35 min |
| crue 08 | fixe | 72 | 17 (17) | 17 | 0 | 390 min | 20 min | 390 min | 20 min | 60 min |
| crue 08 | s4 | 73 | 23 (23) | 23 | 0 | 370 min | 0 min | 370 min | 0 min | 75 min |
| crue 08 | s4v1 s4-regle | 74 | 11 (11) | 11 | 0 | 370 min | 0 min | 370 min | 0 min | 75 min |
| crue 04 | naif | 51 | 97 (97) | 97 | 0 | 370 min | 0 min | 365 min | -5 min | 115 min |
| crue 04 | fixe | 52 | 17 (17) | 17 | 0 | 390 min | 20 min | 360 min | -10 min | 210 min |
| crue 04 | s4 | 53 | 18 (18) | 18 | 0 | 370 min | 0 min | 360 min | -10 min | 240 min |
| crue 04 | s4v1 s4-regle | 54 | 13 (13) | 13 | 0 | 370 min | 0 min | 365 min | -5 min | 240 min |

- « Retard » = instant de la première trame concernée moins l'instant du franchissement (témoin qui voit toutes les mesures). Négatif = le moteur a anticipé.
- **Bit 0** : drapeau `seuil_capteur_actif` (v1.3) posé par le nœud. **Moteur « seuil »** : état `alerte` publié par le moteur du Pi avec la cause `seuil` (dépassement ou dépassement imminent).

## Bilan

- **Le matériel corrobore le PC.** Chaque mode émet exactement le nombre de trames calculé par le banc PC. Une seule trame est perdue en radio sur 293 (crue 08, naïf), et S2 la signale (`trames_perdues`).
- **Alerte :** S4 L1 et S4 v1 réglé lèvent le bit 0 dès le franchissement (0 min de retard), avec 11 à 23 trames au lieu de 97 en naïf. Le mode fixe arrive 20 min après le franchissement, comme sur PC.
- **Moteur du Pi :** il confirme l'alerte au même moment, ou 5 à 10 min plus tôt grâce à sa prévision de dépassement. Sur la crue 04, il rattrape même le retard du mode fixe (−10 min).
- **Aucune alerte ratée** et aucune fausse alerte « seuil » avant la montée réelle.

## Limites

- **Vitesses faussées par l'accélération.** Le moteur calcule la vitesse de montée avec l'heure de réception réelle. Comme les trames arrivent 37,5 fois trop vite, il lève des alertes « montée rapide » très tôt (35 à 240 min simulées) et ses « temps avant dépassement » sont sous-estimés d'autant. Ce n'est pas un défaut des modes : il faudrait un essai en temps réel (8 h par passage) pour juger cette règle.
- **Le moteur a été conçu pour les trames du contrat** : en fin de passage, il passe chaque nœud en état `muet`, ce qui est attendu.
- Deux crues seulement, au réglage du banc PC ; la campagne complète reste celle du PC (`../resultats/`).

## Incident du premier essai (16 h 54)

Le premier lancement s'est arrêté après 5 trames, avec des écarts qui doublaient (11, 34, 76, 160 s) et une carte qui ne répondait plus. Cause : sur le firmware Pycom 1.18, `time.ticks_diff(ancien, nouveau)` prend ses arguments dans l'ordre inverse du MicroPython actuel. Le temps écoulé était donc négatif, et chaque pause s'allongeait. La carte a été reprise par le bouton **SAFE BOOT** de la carte d'extension (appuyé au branchement de l'USB), puis l'ordre a été corrigé dans `main_m2.py`. Le journal de ce premier essai est gardé dans `journaux/mqtt_pi_essai1_interrompu.log` (nœud 81).

## Fichiers

| Fichier | Rôle |
|---|---|
| `firmware/modes_m2.py` | les 4 modes (portage de `src/modes.cpp`), sans radio, tourne sous MicroPython et CPython |
| `firmware/main_m2.py` | programme de l'essai : join OTAA, 8 passages, journal console et `/flash/m2_journal.csv` |
| `firmware/extrait_08.csv`, `extrait_04.csv` | extraits rejoués (format `t_s;date_utc;hauteur_mm`) |
| `journaux/console_lopy4.txt` | console du LoPy4 horodatée (heure de Paris) : une ligne par trame émise |
| `journaux/mqtt_pi.log` | messages S2 et moteur reçus sur le Pi (heure UTC) |
| `analyser.py` | relie les deux journaux et produit le tableau ci-dessus |

## Refaire l'essai

1. Copier sur la carte (`/flash`) : `modes_m2.py`, `main_m2.py`, les deux extraits, et `secrets.py` (APP_EUI, APP_KEY, jamais dans Git).
2. Ajouter les seuils de test dans `seuils.csv` du Pi (une ligne par `node_id`, avec un saut de ligne avant), et lancer l'enregistrement MQTT.
3. Depuis la console du LoPy4, après un démarrage à froid : `exec(open('/flash/main_m2.py').read())`. Durée : 1 h 47.
4. `python analyser.py <console> <journal MQTT>`, puis retirer les seuils de test.
