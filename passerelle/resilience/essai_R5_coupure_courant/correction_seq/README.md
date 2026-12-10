# Correction : pertes de trames non signalées après un redémarrage

**Date :** 9 décembre 2026
**Banc :** Raspberry Pi « opal » (Node-RED 4.1 en conteneur, base `/data/pce92.db`)

## Le défaut (vu pendant l'essai R5)

S2 garde en mémoire le dernier `seq` reçu de chaque nœud. Cette mémoire était vidée à chaque redémarrage de Node-RED. Après la coupure de courant de R5, la première trame (seq 47, après la seq 22) a été acceptée sans contrôle : `lost_before = 0`, aucun événement `trames_perdues`, et un taux de réception de 100 % affiché, alors que 24 trames avaient été perdues.

## La correction

Un petit flux est ajouté dans l'onglet S2 (`plateforme/flows/s2_reception.json` et `plateforme/pi-nodered/flows/tout-opal.json`) :

```
Démarrage (une fois, 0,1 s) ──► Lire les dernières trames (SQLite) ──► Démarrage : recharger la mémoire seq
```

- La requête lit les **64 dernières mesures de chaque nœud**, dans l'ordre d'enregistrement (colonne `id`, et non `received_at`, car l'horloge du Pi peut être fausse juste après le redémarrage), ainsi que les trames reçues en retard (événements `trame_en_retard`).
- La fonction reconstruit la mémoire de « 2. Contrôler seq » : dernier seq, heure de réception, `next_min`, trames reçues (pour reconnaître un doublon en retard) et seq perdus récents (à partir de `lost_before`, moins les trames reçues en retard depuis).
- L'événement `trame_en_retard` contient maintenant aussi `payload_hex`, pour qu'une trame reçue en retard puis renvoyée encore après un redémarrage soit reconnue comme doublon.
- Un nœud déjà vu depuis le démarrage n'est pas modifié. Sans base (première installation), la lecture échoue sans conséquence.

Aucun réglage de Node-RED n'est modifié (pas de contexte persistant à activer dans `settings.js`) : la base de S3 sert de mémoire.

## Tests sans Node-RED

`node plateforme/flows/test_s2.js` : 37 réussis, 0 échec, dont 13 nouveaux (section « Redémarrage de Node-RED ou du Pi ») : le cas de R5 (seq 22 en base, puis seq 47 : 24 trames perdues), pas de fausse perte, doublons immédiat et en retard relus dans la base, pertes et trames en retard relues, nœud qui a aussi redémarré, nœud déjà vu non écrasé, base vide, plusieurs nœuds.

## Essai sur le Pi

Avant l'essai : `flows.json` et la base sauvegardés dans `~/sauvegardes/s2-seq-20261209/`. Le `flows.json` du Pi était identique à `tout-opal.json` de `main`. La requête a d'abord été lancée en lecture seule sur la base réelle : elle redonne bien le dernier seq de chacun des 12 nœuds présents.

Trames envoyées sur `pce92/uplink` avec `mosquitto_pub` (nœud de test 98, source `essai-s2-seq`) :

| Étape | Trame envoyée | Résultat |
|---|---|---|
| départ | seq 10, 11, 12 | 3 mesures normales |
| redémarrage 1 du conteneur `nodered` | | mémoire rechargée : `98:12` (et les 12 autres nœuds) |
| | seq 20 | `lost_before = 7`, événement `trames_perdues` (7, après la seq 12) |
| | seq 15 | événement `trame_en_retard` (pas publiée comme mesure) |
| redémarrage 2 du conteneur | | mémoire rechargée : `98:20` |
| | seq 15 de nouveau | `doublon`, `en_retard: true` |
| | seq 12 de nouveau | `doublon`, `en_retard: true` |
| | seq 21 | mesure normale, `lost_before = 0` |
| redémarrage du Pi (`sudo systemctl reboot`) | | mémoire rechargée : `98:21` |
| | seq 25 | `lost_before = 3`, événement `trames_perdues` |
| | seq 26 | mesure normale |

Avant la correction, les seq 20 et 25 auraient été acceptées avec `lost_before = 0`, et les seq 15 et 12 renvoyées auraient été prises pour un redémarrage du nœud. Les tableaux de bord calculent les pertes et le taux de réception à partir de `lost_before` : ils comptent donc maintenant les trames perdues pendant l'arrêt.

Après le redémarrage du Pi, la route par défaut via le câble du PC est revenue et a été retirée à la main, comme dans R5 (`sudo ip route del default via 192.168.137.1 dev eth0`).

Les lignes du nœud 98 sont restées dans la base du banc (7 mesures, 5 événements).

## Limites

- La mémoire ne contient que les 64 dernières trames d'un nœud, comme en fonctionnement normal.
- Un nœud jamais enregistré dans la base n'a pas de mémoire : sa première trame n'est pas contrôlée.
- Une trame qui arriverait dans les 0,1 s du démarrage, avant la lecture de la base, ne serait pas contrôlée.
- Les trames perdues pendant la panne restent perdues : la correction les **signale**, elle ne les récupère pas.

## Fichiers

| Fichier | Contenu |
|---|---|
| `journaux/etapes.txt` | heures des redémarrages et message « Mémoire seq rechargée » de Node-RED |
| `journaux/mqtt.log` | mesures du nœud 98 et événements publiés par S2 pendant l'essai |
| `journaux/mesures_98.csv` | lignes du nœud 98 dans la base (`mesures` et `evenements`) après l'essai |
