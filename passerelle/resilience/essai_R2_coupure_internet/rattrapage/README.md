# Essai R2, deuxième partie : rattrapage au retour d'Internet

**Date :** 09/12/2026, 23 h 16 – 23 h 33 (heure de Paris).
**Chaîne :** LoPy4 (EU868, SF7) → passerelle RAK5146 → ChirpStack v4 → Node-RED (S2, S3) → moteur d'alerte → **relais OPAL** (`plateforme/pi-nodered/relais_opal/`) → serveur MQTT extérieur.

La première partie de R2 (dossier parent) prouve que la chaîne locale continue sans Internet. Cette partie vérifie le « puis rattrape » : les alertes produites pendant la coupure sont envoyées vers l'extérieur, au format G2 (`docs/export_opal.md`), quand la connexion revient.

## Destination

L'adresse du serveur MQTT d'OPAL n'est pas encore connue. Un serveur de test joue son rôle : `recepteur_test.py`, lancé sur le PC. Il accuse réception de chaque message et l'écrit dans `journaux/recu_serveur_test.csv`. Le Pi le joint par un tunnel SSH (`localhost:18830` sur le Pi → port 1884 du PC).

Le câble entre le PC et le Pi n'est pas coupé quand le Pi perd Internet. Pendant toute la coupure, l'accès du Pi au serveur de test a donc aussi été bloqué (`iptables` et `ip6tables`, paquets jetés sans réponse, comme sur une liaison coupée). Pour le relais, la destination était donc injoignable, comme l'aurait été OPAL.

## Protocole

| Étape | Heure (UTC) | Preuve |
|---|---|---|
| Avant : Internet par le partage de connexion du téléphone, relais connecté au serveur de test | 22:16:14 | `journaux/reseau_avant.txt` : ping OK, HTTP 200, port non bloqué, file vide |
| Le LoPy4 rejoue 8 h de la crue 08 en mode naïf, accéléré ×37,5, `node_id` 77 (seuil de test 766 mm) | 22:16:40 – 22:29:26 | `journaux/console_lopy4.txt` (heure de Paris) |
| Coupure : Wi-Fi désactivé (`nmcli con down`), aucune route par défaut, serveur de test bloqué | 22:17:07 | `journaux/coupure.txt`, `reseau_coupe.txt` : « Network is unreachable », HTTP 000 |
| Fin de la crue, toujours sans Internet : 57 alertes en file | 22:30:03 | `journaux/reseau_pendant.txt` |
| Serveur de test débloqué ; le Wi-Fi ne revient pas (le téléphone a coupé son partage de connexion, faute d'appareil connecté) | 22:30:40 | `journaux/retour.txt`, `reseau_apres_deblocage.txt` |
| Retour d'Internet, après réactivation du partage sur le téléphone | 22:32:52 | `journaux/reseau_apres.txt` : ping OK, HTTP 200, 9 conteneurs en marche (dont `relais-opal`) |

Le seuil de test du nœud 77 a été ajouté dans `seuils.csv` du Pi le temps de l'essai, puis retiré. Le programme du LoPy4 est `main_r2_rattrapage.py`, c'est-à-dire `../main_r2.py` avec le mode naïf (97 trames, une toutes les 8 s) et le nœud 77.

## Résultats

`python bilan.py` :

| Mesure | Résultat |
|---|---|
| Trames émises par le LoPy4 / mesures publiées par S2 | 97 / 97 |
| Messages du moteur pour le nœud 77 | 97, dont 41 en alerte (24 « seuil », 17 « montée rapide ») |
| Alertes G2 attendues (messages du moteur passés dans le convertisseur du relais) | 57 : 17 `TRIGGERED`, 24 `ACTIVE`, 16 `RESOLVED` |
| Alertes mises en file pendant la coupure | 57 (`journaux/file_attente_77.csv`) |
| Alertes reçues par le serveur de test | **57, les mêmes, dans le même ordre** |
| Doublons | 0 |
| Durée du rattrapage | 3,5 s (22:30:44.068 → 22:30:47.558), 4 s après le déblocage |
| Délai entre la mesure et la réception | de 82 s à 790 s, c'est-à-dire la durée de la coupure |
| Envois confirmés (`envoye_a`) | 57 sur 57, chacun en un seul essai |

Le nombre élevé de `TRIGGERED` et `RESOLVED` vient du moteur. Avec l'accélération ×37,5, il calcule des vitesses de montée irréalistes et lève puis retire des alertes « montée rapide », comme déjà noté dans la première partie et dans M2. Le relais transmet fidèlement ces changements d'état.

## Bilan

**Critère « puis rattrape » : réussi.** Aucune alerte produite pendant 13 minutes sans destination n'a été perdue. Toutes sont parties dès le retour de la connexion, dans l'ordre, une seule fois, avec leur heure de mesure d'origine (`occurred_at_utc`).

## Limites

1. **Ce n'est pas le serveur d'OPAL.** L'adresse, le port, les identifiants et l'éventuel TLS d'OPAL ne sont pas connus. Il faudra refaire un envoi réel quand OPALimpact les donnera (réglages `OPAL_*` du relais).
2. **Seules les alertes sont rattrapées.** G2 ne décrit que l'export des alertes. Les mesures brutes restent sur le Pi (base SQLite, API `GET /pce92/mesures`).
3. **QoS 1 = au moins une fois.** Aucun doublon pendant cet essai. Pendant l'essai à blanc (nœud 3, `journaux/essai_a_blanc_recu.csv`), une alerte est arrivée deux fois : une fois renvoyée par paho à la reconnexion (`dup` = 1), puis une seconde fois, 1 s plus tard, parce que la connexion coupée a encore livré son dernier paquet au déblocage. Comme prévu par G2, OPAL doit écarter les doublons avec `alert_event_id`.
4. **La détection d'une connexion morte prend environ 30 s** (`KEEPALIVE_S` = 20). Une alerte publiée dans cet intervalle reste en attente d'accusé, puis paho la renvoie à la reconnexion.
5. **Une seule coupure, d'environ 13 minutes.** Le Wi-Fi est revenu plus tard que le serveur de test, parce que le téléphone avait coupé son partage de connexion. Le rattrapage s'est donc fait par le câble, Internet du Pi encore absent. Cela ne change rien pour le relais, qui ne voit que sa destination.

## Fichiers

| Fichier | Rôle |
|---|---|
| `main_r2_rattrapage.py` | programme du LoPy4 (crue 08, mode naïf, nœud 77) |
| `bilan.py` | compare les alertes du moteur, les alertes attendues et les alertes reçues |
| `journaux/console_lopy4.txt` | console du LoPy4 horodatée (heure de Paris) |
| `journaux/mqtt_pi.log` | mesures et alertes du nœud 77 et événements S2 sur le Mosquitto du Pi (UTC) |
| `journaux/relais_opal.log` | journal du relais (essai à blanc avec le nœud 3, puis cet essai) |
| `journaux/file_attente_77.csv` | file d'attente du relais pour le nœud 77 : mise en file et confirmation de chaque alerte |
| `journaux/recu_serveur_test.csv` | alertes reçues par le serveur de test, avec l'heure de réception |
| `journaux/essai_a_blanc_recu.csv` | alertes reçues pendant l'essai à blanc (injection de trames du nœud 3, coupure simulée) |
| `journaux/coupure.txt`, `retour.txt`, `reseau_*.txt` | commandes de coupure et de retour, état du réseau du Pi à chaque étape |
