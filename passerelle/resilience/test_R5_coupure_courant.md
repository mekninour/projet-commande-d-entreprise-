# R5 Vérifier le redémarrage après une coupure de courant

Objectif : après une coupure d'alimentation, le Pi redémarre, les services repartent seuls et les mesures déjà enregistrées restent lisibles. Les éventuelles pertes pendant l'arrêt sont relevées.

Durée prévue : environ 30 minutes. Le résultat obtenu sera rempli pendant la séance matérielle.

## Préparation

Utiliser une séance d'essai convenue avec l'équipe. Faire d'abord une sauvegarde complète et vérifier qu'elle est sur un support distinct de la carte SD. La perte de courant peut interrompre une écriture : ne pas tester sur l'unique copie des données utiles.

Activer le démarrage de Docker avec le guide d'installation. Node-RED et le moteur sont les conteneurs `nodered` et `moteur-alerte`, lancés depuis `~/nodered`. Les deux services Compose ont `restart: unless-stopped` ; un conteneur arrêté manuellement avant l'essai ne redémarrera pas automatiquement.

```bash
systemctl is-enabled docker
systemctl is-active docker
sudo docker ps
sudo docker inspect -f '{{.Name}} {{.HostConfig.RestartPolicy.Name}} {{.State.Running}} {{.State.StartedAt}}' nodered moteur-alerte
cd ~/nodered
sudo docker compose ps
cd ~/chirpstack-docker
sudo docker compose ps
cd ~/lora-forwarder
sudo docker compose ps
```

Résultat attendu : Docker activé et actif, les deux conteneurs en cours d'exécution avec la politique `unless-stopped`. Conserver les identifiants et dates de démarrage pour les comparer après la coupure. Les réglages du moteur utilisé par l'essai sont dans `~/nodered/moteur/plateforme/config/seuils.csv`.

## Déroulement

1. Faire recevoir au moins dix trames. Utiliser un nœud indépendant du Pi si l'on veut mesurer les pertes radio pendant l'arrêt. Avec l'injecteur lancé sur le Pi, seules la persistance et la reprise des logiciels sont testées.
2. Noter les dernières mesures **déjà présentes dans SQLite**, puis exporter :

   ```bash
   mkdir -p ~/preuves-pce92/R5
   sqlite3 -header -csv ~/nodered/data/pce92.db \
     'SELECT id,node_id,seq,received_at,water_mm FROM mesures ORDER BY id;' \
     > ~/preuves-pce92/R5/mesures-avant.csv
   sqlite3 ~/nodered/data/pce92.db 'PRAGMA quick_check; SELECT COUNT(*) FROM mesures;'
   date -u +%FT%TZ
   ```

3. Photographier ou noter l'heure de la coupure depuis le PC. Couper l'alimentation du Pi pendant deux minutes, en laissant l'émetteur indépendant fonctionner si disponible.
4. Remettre l'alimentation. Mesurer le temps jusqu'au retour de SSH, puis de ChirpStack, du tableau de bord et du moteur. Ne pas lancer manuellement les services avant d'avoir relevé un éventuel échec de redémarrage.
5. Vérifier l'heure du Pi et recevoir une nouvelle trame. Si l'émetteur était l'injecteur du Pi, le relancer après avoir évalué la reprise automatique des services.

## Vérification

```bash
systemctl is-active docker
sudo docker ps
sudo docker inspect -f '{{.Name}} {{.HostConfig.RestartPolicy.Name}} {{.State.Running}} {{.State.StartedAt}}' nodered moteur-alerte
timedatectl status
cd ~/nodered
sudo docker compose ps
cd ~/chirpstack-docker
sudo docker compose ps
cd ~/lora-forwarder
sudo docker compose ps
sqlite3 ~/nodered/data/pce92.db 'PRAGMA quick_check; SELECT COUNT(*) FROM mesures;'
sqlite3 -header -csv ~/nodered/data/pce92.db \
  'SELECT id,node_id,seq,received_at,water_mm FROM mesures ORDER BY id;' \
  > ~/preuves-pce92/R5/mesures-apres.csv
sudo docker logs --since 30m moteur-alerte > ~/preuves-pce92/R5/moteur-apres.txt 2>&1
sudo docker logs --since 30m nodered > ~/preuves-pce92/R5/nodered-apres.txt 2>&1
```

Vérifier que **les deux conteneurs sont repartis seuls**, sans `docker compose up` ni démarrage manuel : ils sont `Up`, leur politique reste `unless-stopped` et leur date de démarrage est postérieure à la remise sous tension. Comparer les deux exports : chaque ligne de `mesures-avant.csv` doit être retrouvée après le redémarrage. Vérifier l'historique dans le tableau de bord. Noter le premier nouveau `seq` et comparer avec le journal de l'émetteur.

Répéter ensuite un redémarrage sans accès Internet, en conservant le réseau local, pour observer l'heure avant la première synchronisation. Noter une date erronée plutôt que de considérer les mesures comme correctement datées.

## Résultat attendu

Les services repartent sans intervention, SQLite répond `ok`, les anciennes mesures reviennent dans l'historique et de nouvelles trames sont traitées. Les temps de reprise sont relevés séparément.

Les trames émises pendant que le Pi est éteint ne peuvent pas être reçues par cette passerelle. Leur récupération dépend du stockage côté nœud R3 et de son intégration ; elle n'est pas considérée acquise par ce test.

## Résultat obtenu

Date et opérateur :

Émetteur et configuration :

Durée réelle de la coupure :

Temps de reprise SSH, ChirpStack, Node-RED et moteur :

Redémarrage automatique de `nodered` et `moteur-alerte`, politiques et dates observées :

Nombre de mesures avant et après, lignes manquantes :

Première nouvelle séquence et pertes pendant l'arrêt :

Heure observée, avec puis sans Internet :

Verdict réussi ou échoué :

Captures, journaux et remarques :
