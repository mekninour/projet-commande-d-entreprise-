# R6 : essai sur le matériel (14/12/2026)

Les 6 essais de la section « Reste à tester sur le vrai matériel » du [README R6](../README.md), faits avec le vrai banc : LoPy4 (`main_r6.py` en fPort 1, contrat v1.5, nœud 60) → passerelle RAK → ChirpStack v4 → Node-RED du Pi (page `/dashboard/seuil-capteur`). Heures en heure de Paris.

## Résultats

| # | Essai | Résultat | Preuve |
|---|---|---|---|
| 1 | `main_r6.py` sur le LoPy4 | **Réussi.** Trames reçues par ChirpStack sur le fPort 1 puis enregistrées en base (nœud 60), bit 0 à 0 avec le seuil par défaut de 800 mm | `evenements_chirpstack.log` (8 h 36), `base_noeud60.csv` |
| 2 | Envoi de 300 mm depuis la page R6 | **Réussi.** `command/down` `01 01 2C 01` (fPort 10, confirmed) ; `txack` à 8 h 38 min 55 ; console : `descendant;port=10;01012c01;seuil;300;immediat` | `evenements_chirpstack.log`, `console_lopy4_partie1.txt` |
| 3 | Uplink suivant | **Réussi.** `ack` avec `acknowledged: true` à 8 h 39 min 27 ; bit 0 à 1 dès 305 mm (seq 12) ; cadence de 15 s environ au lieu de 33 s | `console_lopy4_partie1.txt`, `base_noeud60.csv` (alert = 1) |
| 4 | Débrancher puis rebrancher le LoPy4 | **Réussi.** `demarrage;seuil_mm=300;enregistre=300` : le seuil a survécu en NVS | `console_lopy4_partie2.txt` |
| 5 | Envoyer « désactiver » | **Réussi.** `01 FF FF 01`, `txack` à 8 h 46 min 00, `ack` à 8 h 46 min 32 ; bit 0 resté à 0 de 305 à 507 mm, cadence de 33 s | `console_lopy4_partie2.txt`, `base_noeud60.csv` |
| 6 | Aucun message pendant 10 min | **Réussi.** 19 trames de 8 h 52 à 9 h 02 (seq 16 à 34), aucune perte | `base_noeud60.csv` |

Les deux points de la pile Pycom (firmware 1.18.3) qui restaient à confirmer le sont : `s.recvfrom(64)` en mode non bloquant renvoie bien `(octets, port)` juste après l'envoi, et l'accusé du confirmed downlink part tout seul dans l'uplink suivant.

## Constat sur S2 (hors R6)

Après le redémarrage de l'essai 4, le nœud repart à `seq` 1 et rejoue l'extrait depuis le début : ses premières trames sont identiques, octet pour octet, à celles du début de l'essai. S2 les a classées « doublon » en retard et écartées (seq 1 à 11, voir les événements de `base_noeud60.csv`). La seq 12 diffère (bit 0) et a été reconnue comme un retour en arrière du compteur. En exploitation, un nœud qui redémarre avec la même hauteur d'eau pourrait perdre ses premières trames de la même façon. À traiter dans S2.

## Fichiers

| Fichier | Contenu |
|---|---|
| `console_lopy4_partie1.txt` | Console du LoPy4, essais 1 à 3 |
| `console_lopy4_partie2.txt` | Console du LoPy4 après le redémarrage, essais 4 à 6 |
| `evenements_chirpstack.log` | Événements MQTT de ChirpStack pour le nœud (`join`, `up`, `txack`, `ack`, `command/down`) |
| `base_noeud60.csv` | Mesures et événements du nœud 60 dans la base `pce92.db` du Pi |
