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
| Node-RED | Flux, paramètres, dépendances et fichiers locaux de chiffrement des identifiants |
| Réglages de l'équipe | `seuils.csv`, `parametres_alerte.json` |
| Vérification | Empreintes SHA-256, date et révision Git quand elle est disponible |

Le répertoire de sauvegarde est privé. Il peut contenir les clés d'appareils dans PostgreSQL et les secrets de configuration : il ne doit pas être ajouté dans Git. La clé USB doit être rangée avec le matériel du projet.

Les sessions Redis ne sont pas exportées. Après une reconstruction complète, prévoir une nouvelle jonction OTAA des nœuds. Les rôles globaux PostgreSQL ne sont pas exportés ; l'utilisateur `chirpstack` est recréé par le compose avant la restauration.

## 1 Régler les chemins

Sur le Pi, depuis la racine du projet :

```bash
sudo apt install -y sqlite3
mkdir -p ~/.config/pce92
cp passerelle/resilience/sauvegarde/sauvegarde.env.example ~/.config/pce92/sauvegarde.env
chmod 600 ~/.config/pce92/sauvegarde.env
nano ~/.config/pce92/sauvegarde.env
```

Adapter `BACKUP_DIR` et `MOUNT_POINT` au point de montage réel de la clé USB. Utiliser `lsblk -f` et `findmnt` pour le trouver. Sur un Pi sans bureau, prévoir un montage persistant par UUID ; ne pas se fier à un nom `/dev/sda1` susceptible de changer. Le dossier doit être accessible à l'utilisateur `opal`.

Garder `REQUIRE_MOUNT=1` sur le Pi : le script s'arrête si la clé est absente. Cela évite de remplir la carte SD en croyant écrire sur la clé. Pour un essai PC dans un dossier ordinaire, choisir `REQUIRE_MOUNT=0`.

Par défaut, `PG_MODE=docker`, service `postgres`, utilisateur et base `chirpstack`. Ces noms correspondent au compose officiel et au modèle fourni. L'utilisateur doit pouvoir lancer `docker compose` sans mot de passe, comme dans le guide d'installation.

## 2 Faire une première sauvegarde

```bash
cd ~/projet-commande-d-entreprise-
bash passerelle/resilience/sauvegarde/sauvegarder.sh
```

Résultat attendu : une ligne « Sauvegarde terminée » indique un dossier `sauvegarde_DATE`. Il contient `TERMINE`, `MANIFEST.sha256`, `mesures.sqlite3`, `chirpstack.dump` et `config/`. En mode normal, l'absence de PostgreSQL provoque un échec.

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

Installer d'abord le système, Docker et le dépôt selon le guide. Arrêter Node-RED et le moteur ; ne pas lancer ChirpStack pendant l'import. Le script demande `--confirmer` car la restauration remplace les données et configurations des chemins choisis.

Sur une installation vide, restaurer d'abord les configurations, **avant le premier lancement PostgreSQL**. Cela conserve le mot de passe utilisé par la sauvegarde :

```bash
cd ~/projet-commande-d-entreprise-
COPIE=/media/opal/SAUVEGARDE/pce92/sauvegarde_DATE
bash passerelle/resilience/sauvegarde/restaurer.sh "$COPIE" --confirmer --config-seule
cd ~/chirpstack-docker
docker compose up -d postgres
docker compose exec -T postgres pg_isready -U chirpstack -d chirpstack
```

Attendre que PostgreSQL accepte les connexions. Pour une installation existante, arrêter seulement l'application `chirpstack` et conserver le service `postgres` en marche. Ne pas démarrer un ancien volume PostgreSQL avec une nouvelle version majeure.

Puis restaurer les bases et relancer :

```bash
cd ~/projet-commande-d-entreprise-
bash passerelle/resilience/sauvegarde/restaurer.sh "$COPIE" --confirmer
cd ~/chirpstack-docker
docker compose up -d
cd ~/lora-forwarder
docker compose up -d
sudo systemctl start nodered pce92-moteur
```

Les services Node-RED et `pce92-moteur` doivent avoir été configurés avec le guide de la plateforme. Les paquets Node-RED se réinstallent avec `bash plateforme/installer_pi.sh` si nécessaire. Pour une restauration, installer les logiciels avant de remettre les flux sauvegardés, afin de ne pas les remplacer ensuite par une version plus ancienne.

Le script garde une copie `.avant-restauration-...` d'une base SQLite déjà présente. Il ne démarre ni n'arrête les services : cette étape reste explicite pour éviter des écritures concurrentes pendant le remplacement.

Vérifier ensuite `PRAGMA quick_check`, le nombre de mesures, les dates et les séquences. Ouvrir ChirpStack et contrôler les passerelles, applications et appareils. Faire une jonction OTAA puis recevoir une nouvelle trame. Les données postérieures à la dernière sauvegarde ne peuvent pas être recréées par cette procédure.

## 5 Essais sur PC

Les scripts sont prévus pour Linux et pour WSL sous Windows. Pour l'essai complet, il faut SQLite et PostgreSQL, soit dans Docker, soit en local. Le mode `local` utilise les variables PostgreSQL habituelles `PGHOST`, `PGPORT` et, si besoin, `PGPASSFILE`. Elles se mettent dans le fichier privé avec `export`.

Depuis la racine du dépôt, avec `sqlite3`, `initdb`, `pg_ctl`, `psql`, `pg_dump` et `pg_restore` disponibles :

```bash
python3 passerelle/resilience/sauvegarde/tests/test_sauvegarde.py
```

Le test crée ses propres bases temporaires, remplit les mesures avec le schéma S3 et les trames de l'injecteur, sauvegarde, supprime la base de test, restaure et compare toutes les lignes. Il vérifie aussi les fichiers de configuration, la rétention, l'échec PostgreSQL et le rejet d'une copie modifiée. Il n'utilise pas une base de la passerelle.

Sans serveur PostgreSQL, `--sqlite-seule` limite le test à SQLite ; ce résultat partiel ne valide pas ChirpStack. Un fichier de configuration avec `PG_MODE=none` produit également une sauvegarde partielle, annoncée dans le journal.

Les résultats obtenus dans cette préparation sont consignés dans `resultats_test_PC.md`. Le test sur le Pi et le lancement nocturne réel restent à vérifier avec R5.

## Références

- [SQLite Online Backup](https://sqlite.org/backup.html).
- [pg_dump](https://www.postgresql.org/docs/17/app-pgdump.html) et [pg_restore](https://www.postgresql.org/docs/17/app-pgrestore.html).
