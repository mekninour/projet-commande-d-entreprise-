# R1 Stockage local de la passerelle

Projet PCE 92 — OPALimpact — Livrable 2

Mohamed Amine Dahbi — 26 novembre 2026

## Objectif

La passerelle doit continuer à conserver et à exploiter les mesures lorsqu'elle perd l'accès à Internet. Cette fonction est utile sur un site où la connexion est instable : une panne du réseau extérieur ne doit pas interrompre la surveillance locale.

## Solution retenue

La chaîne fonctionne sur le Raspberry Pi. Le concentrateur RAK transmet les paquets au Gateway Bridge, puis ChirpStack publie les données dans le broker MQTT local. Le flux de réception S2 de Node-RED décode les trames et contrôle les numéros de séquence. Le flux S3 enregistre les mesures acceptées et les événements dans une base SQLite, `~/.node-red/pce92.db`.

SQLite évite d'ajouter un serveur pour l'historique applicatif. Le fichier reste sur la carte SD du Pi et peut être interrogé même si Internet est indisponible. PostgreSQL, déjà utilisé par ChirpStack pour sa gestion des appareils, reste une base distincte.

La table `mesures` conserve notamment le nœud, la date de réception en UTC, la hauteur d'eau, l'état de validité, la batterie, la séquence et les informations radio. La table `evenements` garde les pertes détectées, doublons, rejets, retours de compteur et trames reçues en retard. Une contrainte d'unicité évite d'insérer deux fois une mesure ayant le même nœud, la même date de réception et la même séquence.

Le stockage utilise le mode WAL de SQLite. Les écritures passent par un journal transactionnel. Cela contribue à la cohérence de la base, mais ne dispense pas d'un essai de coupure d'alimentation sur le matériel réel.

## Comportement pendant une coupure Internet

Le serveur LoRaWAN, MQTT, Node-RED, la base et le moteur d'alerte restent sur le Pi. Si l'alimentation, la radio et le réseau local sont maintenus, la collecte et le calcul des alertes peuvent continuer sans réseau extérieur. Le tableau de bord reste consultable depuis un appareil du réseau local.

Au retour d'Internet, les mesures sont déjà dans la base : elles n'ont pas à être réinjectées pour redevenir visibles localement. La synchronisation vers une plateforme OPAL distante n'est pas encore implémentée. La reprise décrite ici correspond donc à la continuité locale et à la conservation de l'historique.

Après un redémarrage de Node-RED, le flux S3 recharge les sept derniers jours de mesures et d'événements vers les tableaux de bord. L'historique plus ancien reste dans SQLite et peut être consulté ou exporté en CSV par l'interface prévue dans S3.

## Sauvegarde et restauration

Le stockage local ne protège pas contre la panne de la carte SD. Un script complémentaire réalise une sauvegarde datée de SQLite avec `.backup`, exporte PostgreSQL avec `pg_dump` et copie les configurations utiles. Il conserve les sept dernières copies complètes. Un timer permet de le lancer chaque nuit, avec un support USB distinct de la carte SD.

La restauration vérifie les empreintes des fichiers, remet les bases et les configurations, puis laisse l'opérateur relancer les services. Les données créées après la dernière sauvegarde réussie ne peuvent pas être récupérées par cette copie. Les sessions Redis n'étant pas exportées, une reconstruction complète prévoit une nouvelle jonction OTAA.

## Validation et limites

La préparation sur PC utilise le schéma SQLite S3 et des mesures produites à partir de l'injecteur du projet. Le protocole vérifie la sauvegarde d'une base WAL, la suppression puis la restauration d'une base de test, ainsi que la récupération des lignes et des configurations. Les résultats exécutés sont conservés dans `passerelle/resilience/sauvegarde/resultats_test_PC.md`.

L'essai R2 doit encore confirmer sur le Pi que les trames reçues pendant une coupure Internet sont toutes enregistrées et que les alertes continuent. L'essai R5 vérifie la reprise des services et la conservation des données après une coupure de courant. Leurs fiches sont prêtes ; leurs résultats seront renseignés pendant la séance matérielle.

Plusieurs limites doivent être suivies. L'heure du Pi peut être incorrecte après un redémarrage sans source de temps. Le contrôle des séquences de S2 est actuellement en mémoire et repart de zéro au redémarrage de Node-RED. Enfin, les trames émises pendant que la passerelle est éteinte relèvent du rattrapage côté nœud R3, qui doit être intégré et testé séparément.

## Fichiers de référence

- `plateforme/flows/s3_stockage.json` et `s3_schema.sql` : stockage des mesures et événements.
- `plateforme/flows/README.md` : fonctionnement et limites de S2 et S3.
- `passerelle/resilience/test_R2_coupure_internet.md` et `test_R5_coupure_courant.md` : protocoles matériels.
- `passerelle/resilience/sauvegarde/` : scripts, planification et essais PC.
