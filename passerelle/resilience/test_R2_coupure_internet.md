# R2 Vérifier la collecte sans Internet

Objectif : pendant une coupure Internet, les trames reçues par le Pi restent enregistrées dans SQLite et visibles localement. Le moteur doit continuer à calculer les alertes.

Durée prévue : environ 30 minutes. La fiche est prête pour la séance matérielle ; le résultat obtenu sera rempli après l'essai.

## Préparation

Le Pi, le packet forwarder, ChirpStack, Mosquitto et les conteneurs `nodered` et `moteur-alerte` sont démarrés (`sudo docker ps`). Le PC de consultation reste sur le même réseau local. Ouvrir le tableau de bord et une session SSH.

Utiliser le nœud réel si disponible. Sinon, lancer l'injecteur **sur le Pi**, pour ne pas dépendre d'une liaison Internet. Pour un essai applicatif distinct, ajouter dans `~/nodered/moteur/plateforme/config/seuils.csv` une ligne `60000,ESSAI-R2,300`, sans modifier les lignes existantes. Le moteur la lira à la mesure suivante.

Préparer les preuves :

```bash
mkdir -p ~/preuves-pce92/R2
date -u +%FT%TZ | tee ~/preuves-pce92/R2/debut.txt
timedatectl status > ~/preuves-pce92/R2/heure-avant.txt
ip -4 route show default > ~/preuves-pce92/R2/route-avant.txt
sudo docker ps > ~/preuves-pce92/R2/conteneurs-avant.txt
sqlite3 ~/nodered/data/pce92.db 'SELECT COALESCE(MAX(id),0) FROM mesures;' \
  | tee ~/preuves-pce92/R2/dernier-id-avant.txt
```

Noter l'identifiant du nœud suivi et le dernier `seq`. Dans la suite, remplacer `ID_AVANT` par le nombre lu et `60000` par le nœud réellement testé si nécessaire.

## Déroulement

1. Vérifier quelques trames avant la coupure. Si l'on utilise l'injecteur, lancer dans un autre terminal du Pi :

   ```bash
   cd ~/projet-commande-d-entreprise-/plateforme/injecteur
   python3 injecteur.py --scenario montee --node-id 60000 --periode 1 --vitesse 1
   ```

   La série produit 21 trames espacées d'une minute. Elle contient une montée puis une baisse. Ce cas vérifie l'application ; il ne valide pas la radio.

2. Après trois trames, couper uniquement l'accès Internet. Garder la radio LoRa, le Wi-Fi ou Ethernet local et l'alimentation. Sur un réseau d'essai, on peut débrancher le WAN du routeur. Sinon, depuis une session SSH locale, supprimer temporairement l'unique route IPv4 par défaut :

   ```bash
   sudo ip -4 route del default
   ip -4 route show default
   curl -4 --connect-timeout 5 --max-time 8 https://example.com
   ```

   Résultat attendu : pas de route IPv4 par défaut, requête Internet en échec, SSH et tableau de bord local accessibles. Si le réseau utilise IPv6, le désactiver sur le réseau d'essai ou couper son accès WAN également. Si la route revient automatiquement, noter que la coupure n'a pas été maintenue et refaire l'essai.

3. Laisser passer au moins dix trames pendant la coupure. Vérifier l'évolution du niveau, l'alerte et les nouvelles lignes SQLite. Ne pas redémarrer les services pendant cet essai.
4. Rétablir le WAN. Avec la méthode de la route, remettre exactement la route relevée :

   ```bash
   read -r -a route < ~/preuves-pce92/R2/route-avant.txt
   sudo ip -4 route replace "${route[@]}"
   curl -4 --connect-timeout 5 --max-time 8 https://example.com
   ```

   Cette méthode suppose une seule route par défaut. Sur un réseau plus complexe, utiliser le WAN du routeur d'essai.

5. Attendre la fin du scénario, puis conserver l'historique et les journaux.

## Vérification

```bash
sqlite3 -header -csv ~/nodered/data/pce92.db \
  'SELECT id,seq,received_at,water_mm FROM mesures WHERE node_id=60000 AND id>ID_AVANT ORDER BY id;' \
  > ~/preuves-pce92/R2/mesures.csv
sqlite3 ~/nodered/data/pce92.db 'PRAGMA quick_check;'
sudo docker ps > ~/preuves-pce92/R2/conteneurs-apres.txt
sudo docker logs --since 30m moteur-alerte > ~/preuves-pce92/R2/moteur.txt 2>&1
sudo docker logs --since 30m nodered > ~/preuves-pce92/R2/nodered.txt 2>&1
timedatectl status > ~/preuves-pce92/R2/heure-apres.txt
```

Comparer les `seq` dans l'ordre d'arrivée : leur différence modulo 65536 doit être 1 pour le scénario sans perte. Si l'injecteur a terminé, 21 mesures sont attendues pour cette série. L'heure, le niveau et la séquence doivent correspondre à son journal.

Prendre une capture du tableau de bord pendant la coupure et une après le retour. Vérifier que l'état vient du moteur, puis qu'il revient à la normale après la baisse du niveau.

## Résultat attendu

Les mesures effectivement reçues pendant la coupure sont toutes dans SQLite, les alertes continuent et l'affichage local reste utilisable. Le retour d'Internet ne doit pas dupliquer les mesures. La base répond `ok`.

Dans l'architecture actuelle, aucun serveur distant n'est nécessaire à la collecte et aucune synchronisation distante n'est encore implémentée. Cet essai valide la continuité locale, pas une retransmission vers OPAL.

Observer l'heure du Pi. Un redémarrage sans Internet constitue un cas complémentaire à relever dans R5.

## Résultat obtenu

Date et opérateur :

Nœud et mode de test :

Séquences avant, pendant et après :

Nombre attendu et nombre enregistré :

Heure et alertes observées :

Verdict réussi ou échoué :

Captures, journaux et remarques :
