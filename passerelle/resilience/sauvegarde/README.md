# Sauvegarder et restaurer la passerelle

La sauvegarde protège l'historique et la configuration si la carte SD doit être remplacée. Elle ne remplace pas le stockage local R1 ni les essais R2 et R5.

`sauvegarder.sh` crée un dossier daté avec la base SQLite, un export PostgreSQL et les configurations. Il garde les sept dernières sauvegardes terminées. Un échec n'efface pas les anciennes copies. `restaurer.sh` vérifie les fichiers avant de les remettre en place.

## Contenu sauvegardé

| Élément | Copie produite |
|---|---|
| Mesures et événements | `mesures.sqlite3`, avec la commande SQLite `.backup` |
| Base ChirpStack | `chirpstack.dump`, export `pg_dump -Fc` |
| ChirpStack | Compose, `.env`, répertoire `configuration/` |
| Packet forwarder | Compose, `.env` et dossier `config/` s'ils existent |
| Node-RED (`~/nodered/data`) | Flux, `settings.js`, manifestes npm et fichiers locaux de chiffrement des identifiants |
| Déploiement Docker (`~/nodered`) | Compose, `.env` s'il existe, répertoires `codec/` et `moteur/` |
| Réglages actifs du moteur | `moteur/plateforme/config/seuils.csv` et `parametres_alerte.json`, dans la copie du moteur déployé |
| Vérification | Empreintes SHA-256, date et révision Git quand elle est disponible |

Le répertoire de sauvegarde est privé. Il peut contenir les clés d'appareils dans PostgreSQL et les secrets de configuration : il ne doit pas être ajouté dans Git. La clé USB doit être rangée avec le matériel du projet.

Les sessions Redis ne sont pas exportées. Après une reconstruction complète, prévoir une nouvelle jonction OTAA des nœuds. Les rôles globaux PostgreSQL ne sont pas exportés ; l'utilisateur `chirpstack` est recréé par le compose avant la restauration.

## 1 Régler les chemins et les droits

Sur le Pi, depuis la racine du projet :

```bash
sudo apt install -y sqlite3
mkdir -p ~/.config/pce92
cp passerelle/resilience/sauvegarde/sauvegarde.env.example ~/.config/pce92/sauvegarde.env
chmod 600 ~/.config/pce92/sauvegarde.env
nano ~/.config/pce92/sauvegarde.env
```

Les chemins par défaut sont `NODE_RED_ROOT="$HOME/nodered"`, `NODE_RED_DIR="$NODE_RED_ROOT/data"` et `SQLITE_DB="$NODE_RED_DIR/pce92.db"`. Le script sauvegarde les réglages de `~/nodered/moteur/plateforme/config`, puis les restaure à cet emplacement, sans remplacer la configuration du dépôt Git.

Vérifier que l'utilisateur qui lance la sauvegarde peut traverser `data/` et lire la base :

```bash
id
ls -ldn ~/nodered/data
ls -ln ~/nodered/data/pce92.db
test -x ~/nodered/data && test -r ~/nodered/data/pce92.db && echo 'Base accessible'
sudo docker exec nodered id
sudo docker exec nodered sh -c 'test -r /data/pce92.db && test -w /data && test -w /data/pce92.db && echo "Volume accessible"'
```

L'image Node-RED utilise l'UID 1000, normalement celui d'`opal` sur ce Pi. Si les fichiers ont été créés par root, rétablir leur propriétaire avec `sudo chown -R 1000:1000 ~/nodered/data`, puis revérifier les commandes ci-dessus. Si l'UID d'`opal` diffère, adapter les droits avec l'équipe pour que le conteneur puisse écrire et que l'opérateur puisse lire. Refaire ces vérifications après une restauration ou un changement de support.

Adapter `BACKUP_DIR` et `MOUNT_POINT` au point de montage réel de la clé USB. Utiliser `lsblk -f` et `findmnt` pour le trouver. Sur un Pi sans bureau, prévoir un montage persistant par UUID ; ne pas se fier à un nom `/dev/sda1` susceptible de changer. Le dossier doit être accessible à l'utilisateur `opal`.

Garder `REQUIRE_MOUNT=1` sur le Pi : le script s'arrête si la clé est absente. Cela évite de remplir la carte SD en croyant écrire sur la clé. Pour un essai PC dans un dossier ordinaire, choisir `REQUIRE_MOUNT=0`.

Par défaut, `PG_MODE=docker`, service `postgres`, utilisateur et base `chirpstack`. Ces noms correspondent au compose officiel et au modèle fourni. Les commandes manuelles ci-dessous utilisent `sudo`. Le script et son timer restent exécutés par `opal`, qui doit appartenir au groupe `docker` et pouvoir lancer `docker compose` sans mot de passe, comme dans le guide d'installation.

## 2 Faire une première sauvegarde

```bash
cd ~/projet-commande-d-entreprise-
bash passerelle/resilience/sauvegarde/sauvegarder.sh
```

Résultat attendu : une ligne « Sauvegarde terminée » indique un dossier `sauvegarde_DATE`. Il contient `TERMINE`, `MANIFEST.sha256`, `mesures.sqlite3`, `chirpstack.dump` et `config/`. En mode normal, l'absence de PostgreSQL provoque un échec.

Dans `config/`, `node-red/` contient les fichiers sélectionnés de `data/`, et `nodered/` contient le Compose, `codec/` et `moteur/`, dont les réglages actifs. `node_modules/` n'est pas copié : ses dépendances se réinstallent à partir des manifestes npm sauvegardés. Éviter de modifier les configurations pendant une sauvegarde.

Pour contrôler une copie, remplacer le chemin ci-dessous par le dossier affiché :

```bash
cd /media/opal/SAUVEGARDE/pce92/sauvegarde_DATE
sha256sum --check MANIFEST.sha256
sqlite3 mesures.sqlite3 'PRAGMA quick_check; SELECT COUNT(*) FROM mesures;'
```

Résultats attendus : empreintes valides, `ok`, puis le nombre de mesures.

## 3 Lancer chaque nuit

Les unités fournies utilisent un timer systemd utilisateur à 02 h, selon l'heure du Pi. `Persistent=true` déclenche une exécution au retour du Pi si l'échéance a été manquée.

```bash
cd ~/projet-commande-d-entreprise-
chmod +x passerelle/resilience/sauvegarde/*.sh
mkdir -p ~/.config/systemd/user
cp passerelle/resilience/sauvegarde/pce92-sauvegarde.{service,timer} ~/.config/systemd/user/
systemctl --user daemon-reload
systemctl --user enable --now pce92-sauvegarde.timer
sudo loginctl enable-linger opal
systemctl --user list-timers pce92-sauvegarde.timer
```

Si le projet a un autre nom de dossier, adapter `ExecStart` dans le service. Tester sans attendre la nuit :

```bash
systemctl --user start pce92-sauvegarde.service
journalctl --user -u pce92-sauvegarde.service -n 30 --no-pager
```

Résultat attendu : statut réussi et nouvelle sauvegarde complète. Si le support USB est absent à l'heure prévue, le service échoue ; consulter le journal et relancer après remise du support.

## 4 Restaurer après remplacement de la carte SD

Installer d'abord le système, Docker et le dépôt selon le guide. Sur une installation existante, arrêter les deux conteneurs applicatifs avant de remplacer la base. Arrêter aussi l'application ChirpStack en gardant PostgreSQL démarré pour l'import :

```bash
cd ~/nodered
sudo docker compose stop
cd ~/chirpstack-docker
sudo docker compose stop chirpstack
```

Sur une carte SD vierge, ne pas lancer les applications avant d'avoir restauré leur configuration. Le script demande `--confirmer` car la restauration remplace les données et configurations des chemins choisis.

Sur une installation vide, restaurer d'abord les configurations, **avant le premier lancement PostgreSQL**. Cela conserve le mot de passe utilisé par la sauvegarde :

```bash
cd ~/projet-commande-d-entreprise-
COPIE=/media/opal/SAUVEGARDE/pce92/sauvegarde_DATE
bash passerelle/resilience/sauvegarde/restaurer.sh "$COPIE" --confirmer --config-seule
cd ~/chirpstack-docker
sudo docker compose up -d postgres
sudo docker compose exec -T postgres pg_isready -U chirpstack -d chirpstack
```

Attendre que PostgreSQL accepte les connexions. Pour une installation existante, arrêter seulement l'application `chirpstack` et conserver le service `postgres` en marche. Ne pas démarrer un ancien volume PostgreSQL avec une nouvelle version majeure.

Puis restaurer les bases et relancer :

```bash
cd ~/projet-commande-d-entreprise-
bash passerelle/resilience/sauvegarde/restaurer.sh "$COPIE" --confirmer
cd ~/chirpstack-docker
sudo docker compose up -d
cd ~/lora-forwarder
sudo docker compose up -d
cd ~/nodered
sudo docker compose run --rm --no-deps --entrypoint npm nodered install --prefix /data --no-fund --no-audit
sudo docker compose build moteur
sudo docker compose up -d
sudo docker ps
sudo docker logs --tail=40 nodered
sudo docker logs --tail=40 moteur-alerte
```

La commande npm réinstalle les modules depuis le `package.json` sauvegardé, sans réimporter un ancien flux du dépôt. Le codec et le moteur sont repris depuis la sauvegarde. Vérifier les droits de `~/nodered/data` selon l'étape 1 avant de relancer Node-RED. Le programme conserve les permissions de lecture des fichiers copiés et rend la base restaurée privée (mode 600).

Le script garde une copie `.avant-restauration-...` d'une base SQLite déjà présente. Il ne démarre ni n'arrête les services : cette étape reste explicite pour éviter des écritures concurrentes pendant le remplacement.

Vérifier ensuite `PRAGMA quick_check`, le nombre de mesures, les dates et les séquences. Ouvrir ChirpStack et contrôler les passerelles, applications et appareils. Faire une jonction OTAA puis recevoir une nouvelle trame. Les données postérieures à la dernière sauvegarde ne peuvent pas être recréées par cette procédure.

## 5 Essais sur PC

Les scripts sont prévus pour Linux et pour WSL sous Windows. Pour l'essai complet, il faut SQLite et PostgreSQL, soit dans Docker, soit en local. Le mode `local` utilise les variables PostgreSQL habituelles `PGHOST`, `PGPORT` et, si besoin, `PGPASSFILE`. Elles se mettent dans le fichier privé avec `export`.

Depuis la racine du dépôt, avec `sqlite3`, `initdb`, `pg_ctl`, `psql`, `pg_dump` et `pg_restore` disponibles :

```bash
python3 passerelle/resilience/sauvegarde/tests/test_sauvegarde.py
```

Le test crée une installation temporaire `nodered/data`, `nodered/codec` et `nodered/moteur`. Il remplit les mesures avec le schéma S3 et les trames de l'injecteur, sauvegarde, supprime la base et les fichiers Docker, puis restaure et compare toutes les lignes et tous les fichiers. Il vérifie aussi les droits des données privées, les réglages actifs du moteur distincts de ceux du dépôt, la rétention, l'échec PostgreSQL et le rejet d'une copie modifiée. Il n'utilise pas une base de la passerelle.

Sans serveur PostgreSQL, `--sqlite-seule` limite le test à SQLite ; ce résultat partiel ne valide pas ChirpStack. Un fichier de configuration avec `PG_MODE=none` produit également une sauvegarde partielle, annoncée dans le journal.

Les résultats obtenus dans cette préparation sont consignés dans `resultats_test_PC.md`. Le test sur le Pi et le lancement nocturne réel restent à vérifier avec R5.

## Références

- [SQLite Online Backup](https://sqlite.org/backup.html).
- [pg_dump](https://www.postgresql.org/docs/17/app-pgdump.html) et [pg_restore](https://www.postgresql.org/docs/17/app-pgrestore.html).
