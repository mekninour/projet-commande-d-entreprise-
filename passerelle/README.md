# Installer la passerelle LoRaWAN

Ce guide permet de reconstruire la passerelle du projet PCE 92 à partir d'une carte SD vide. Il couvre le Raspberry Pi, le RAK5146 SPI, le packet forwarder, ChirpStack et la plateforme Docker Node-RED avec son moteur d'alerte.

Les commandes utilisent l'utilisateur `opal` et le nom d'hôte `opal`. Si un autre compte a été choisi, adapter ces noms. Les commandes pour le Pi se lancent dans sa session SSH.

## 1 Matériel et limites

Prévoir un Raspberry Pi 4 avec alimentation, une carte microSD de 32 Go ou plus, un RAK5146 SPI avec Pi HAT, une antenne adaptée et un câble u.FL vers SMA. Un PC prépare la carte ; Internet sert aux téléchargements. La validation radio demande aussi un nœud LoRaWAN avec ses identifiants OTAA.

Ne jamais alimenter le RAK sans son antenne. Couper l'alimentation du Pi avant de monter le HAT ou de toucher au connecteur u.FL.

Selon le retour de l'équipe du 9 décembre 2026, la chaîne fonctionne de bout en bout à **très courte distance**. L'antenne disponible, marquée 470–510 MHz (CN470), n'est pas adaptée au 868 MHz : **la portée n'est pas validée**. Le réglage `BAND` ne remplace ni les filtres radio ni l'antenne. Pour le déploiement EU868, vérifier la référence du RAK5146 **SPI EU868**, utiliser une antenne 868 MHz et refaire les essais de portée. Les journaux du 15 novembre en `cn_470_510` décrivent un ancien état d'installation.

## 2 Préparer la carte SD et SSH

Sur le PC, ouvrir [Raspberry Pi Imager](https://www.raspberrypi.com/software/). Choisir Raspberry Pi 4, Raspberry Pi OS Lite 64 bits, puis la carte SD. Régler le nom d'hôte `opal`, l'utilisateur `opal`, le réseau et SSH. Le mot de passe se saisit dans Imager, jamais dans le dépôt. Écrire la carte, la placer dans le Pi et démarrer.

Depuis PowerShell ou le terminal du PC :

```bash
ssh opal@opal.local
```

Résultat attendu : `opal@opal:~ $`. Si le nom n'est pas résolu, utiliser l'adresse IP indiquée par le routeur ou un écran branché au Pi.

Sur le Pi :

```bash
hostname
hostname -I
uname -m
cat /etc/os-release
sudo apt update
sudo apt upgrade -y
sudo apt install -y git curl openssl sqlite3 mosquitto-clients
timedatectl status
```

Résultats attendus : nom `opal`, une adresse locale, architecture `aarch64`, système à jour. Vérifier l'heure avant les essais, notamment après un redémarrage sans Internet.

Preuve à recueillir sur le matériel : capture de Raspberry Pi Imager montrant SSH activé, sans mot de passe visible ; voir [le suivi des captures](images/README.md).

## 3 Activer le SPI et monter le RAK

Sur le Pi :

```bash
sudo raspi-config nonint do_spi 0
sudo reboot
```

Se reconnecter, puis vérifier les périphériques :

```bash
ssh opal@opal.local
ls -l /dev/spidev0.0 /dev/gpiochip0
```

Résultat attendu : les deux fichiers existent. Éteindre le Pi avec `sudo poweroff`, attendre l'arrêt, débrancher l'alimentation, monter le HAT et le concentrateur, puis brancher l'antenne. Rebrancher et se reconnecter.

Preuve à recueillir : capture réelle de `ls -l /dev/spidev0.0 /dev/gpiochip0` dans la session du Pi.

## 4 Installer Docker et récupérer le projet

Sur le Pi, utiliser l'installateur Docker officiel :

```bash
curl -fsSL https://get.docker.com -o /tmp/get-docker.sh
sudo sh /tmp/get-docker.sh
sudo systemctl enable --now docker
sudo usermod -aG docker opal
exit
```

Se reconnecter pour appliquer le groupe Docker :

```bash
ssh opal@opal.local
docker version
docker compose version
git clone https://github.com/mekninour/projet-commande-d-entreprise-.git
cd ~/projet-commande-d-entreprise-
```

Résultat attendu : le client et le serveur Docker répondent, Compose affiche sa version et le dépôt existe.

## 5 Installer ChirpStack

Sur une **nouvelle carte SD**, copier la configuration fournie :

```bash
cp -a ~/projet-commande-d-entreprise-/passerelle/chirpstack ~/chirpstack-docker
cd ~/chirpstack-docker
bash initialiser.sh
docker compose config --quiet
docker compose up -d
docker compose ps
docker compose logs --tail=40 chirpstack chirpstack-gateway-bridge
```

Résultat attendu : ChirpStack, Gateway Bridge, PostgreSQL, Redis et Mosquitto sont démarrés. La base s'initialise au premier lancement. Le fichier privé `.env` est créé automatiquement et ne doit pas aller dans Git.

Sur le Pi déjà installé, garder le compose et les volumes existants. Ce modèle n'est pas une migration de PostgreSQL 14 vers 17.

La configuration active EU868, le Gateway Bridge UDP sur 1700 et MQTT en JSON. Le broker est accessible sur le Pi à `localhost:1883`.

Depuis le PC, ouvrir `http://opal.local:8080` ou utiliser l'IP du Pi. À la première connexion d'une installation vierge, utiliser le compte administrateur initial indiqué dans la documentation ChirpStack, puis changer son mot de passe. Aucun identifiant de connexion n'est enregistré ici.

La configuration fournie a été vérifiée sur PC. La chaîne déjà installée fonctionne à très courte distance selon le retour de l'équipe ; une réinstallation complète avec ce guide doit encore être vérifiée sur le Pi.

## 6 Configurer le concentrateur

Sur le Pi :

```bash
mkdir -p ~/lora-forwarder
cp ~/projet-commande-d-entreprise-/passerelle/concentrateur/compose.yaml ~/lora-forwarder/compose.yaml
cd ~/lora-forwarder
docker compose config --quiet
docker compose up -d
docker compose logs --tail=80 udp-packet-forwarder
```

Le fichier fixe `MODEL=RAK5146`, `INTERFACE=SPI`, `BAND=eu_863_870`, `SERVER_HOST=127.0.0.1` et `SERVER_PORT=1700`. Le serveur est le Gateway Bridge de l'étape précédente.

Résultats attendus avec le matériel EU868 : le concentrateur démarre, la bande affichée est `eu_863_870` et un EUI de 16 chiffres hexadécimaux apparaît. Noter cet EUI pour ChirpStack. Un conteneur « Up » ne suffit pas à valider la radio.

Preuve à recueillir : capture réelle du journal du concentrateur montrant le modèle, la bande, le démarrage et les paquets reçus. La réception actuelle à très courte distance ne valide pas la portée avec l'antenne CN470.

## 7 Créer la passerelle et le nœud dans ChirpStack

Dans le tenant du projet :

1. Dans **Gateways**, créer `passerelle-opal` et recopier l'EUI du forwarder. Choisir EU868 si la région est demandée.
2. Dans **Device profiles**, créer un profil EU868, classe A et OTAA. La version LoRaWAN doit correspondre à celle de la bibliothèque du nœud.
3. Créer l'application `pce92-crues`.
4. Ajouter l'appareil avec son DevEUI et ce profil. Dans **Keys**, saisir l'AppKey fournie avec le firmware. Le JoinEUI et les autres clés doivent aussi correspondre si la version les utilise.
5. Démarrer le nœud. Vérifier sa jonction puis un événement **up** dans **Events**.

Le codec applicatif n'est pas nécessaire dans ChirpStack : le flux S2 de Node-RED utilise le décodeur du dépôt. La trame de référence est dans `trame/exemples/exemples_trames.csv`, au contrat v1.2.

Pour vérifier MQTT sur le Pi :

```bash
mosquitto_sub -h localhost -t 'application/+/device/+/event/up' -v
```

Résultat attendu : un message JSON après une émission réelle. Arrêter avec `Ctrl+C`.

La réception jusqu'au tableau de bord a été signalée par l'équipe à très courte distance. Pour documenter ce résultat, recueillir les captures réelles de la passerelle en ligne et d'un événement `up`, sans afficher de clé. Le [suivi des captures](images/README.md) distingue les preuves attendues des anciens journaux remis en page.

## 8 Installer la plateforme et préparer les essais

Node-RED et le moteur d'alerte tournent dans deux conteneurs sur le Pi. Leur Compose est dans `plateforme/pi-nodered/`. Le répertoire hôte `~/nodered/data` est monté dans `/data` ; la base est donc `~/nodered/data/pce92.db` sur le Pi et `/data/pce92.db` dans les conteneurs.

Sur une installation vierge, copier la plateforme et le codec :

```bash
cd ~/projet-commande-d-entreprise-
mkdir -p ~/nodered
cp -a plateforme/pi-nodered/. ~/nodered/
mkdir -p ~/nodered/codec ~/nodered/data
cp trame/decodeur/codec.js ~/nodered/codec/codec.js
```

Importer le flux complet **avant le premier démarrage** en le copiant dans le fichier de flux de Node-RED. Ajouter le codec au contexte global :

```bash
cp ~/nodered/flows/tout-opal.json ~/nodered/data/flows.json
cat > ~/nodered/data/settings.js <<'EOF'
module.exports = {
    flowFile: "flows.json",
    functionGlobalContext: {
        codec: require("/codec/codec.js")
    }
};
EOF
cat > ~/nodered/data/package.json <<'EOF'
{"name":"pce92-passerelle","version":"1.0.0","private":true}
EOF
sudo chown -R 1000:1000 ~/nodered/data
```

L'image Node-RED utilise l'UID 1000 : il doit pouvoir lire et écrire dans `data/`. Sur le Pi déjà configuré, conserver `data/` et `settings.js`, vérifier la ligne `codec` existante, puis importer `~/nodered/flows/tout-opal.json` depuis **Menu → Import** dans l'éditeur si une mise à jour des flux est nécessaire. Éviter d'importer deux fois les mêmes onglets.

Les modules nécessaires au flux sont **`@flowfuse/node-red-dashboard`** (Dashboard 2.0) et **`node-red-node-sqlite`**. Les installer dans le volume `/data` avec l'image Node-RED :

```bash
cd ~/nodered
sudo docker compose run --rm --no-deps --entrypoint npm nodered install --prefix /data --no-fund --no-audit @flowfuse/node-red-dashboard node-red-node-sqlite
sudo docker compose config --quiet
sudo docker compose build moteur
sudo docker compose up -d
sudo docker ps
sudo docker logs --tail=40 nodered
sudo docker logs --tail=40 moteur-alerte
```

Le moteur installe sa dépendance Python `paho-mqtt` pendant la construction de son image. Les deux services utilisent `restart: unless-stopped` et le réseau de l'hôte pour joindre MQTT à `localhost:1883`. Docker doit démarrer avec le Pi (`sudo systemctl enable --now docker`).

Depuis le PC, ouvrir `http://opal.local:1880` pour l'éditeur et `http://opal.local:1880/dashboard` pour les vues. Vérifier qu'aucun module n'est signalé comme manquant, que le codec est chargé, puis qu'une trame apparaît dans les vues et dans SQLite :

```bash
sqlite3 ~/nodered/data/pce92.db 'PRAGMA quick_check; SELECT COUNT(*) FROM mesures;'
```

Les réglages actifs sont `~/nodered/moteur/plateforme/config/seuils.csv` et `parametres_alerte.json` dans le même dossier. C'est cette copie déployée que le moteur lit.

Le [document R1 pour le L2](resilience/R1_stockage_local_L2.md) décrit le stockage local et ses limites. Sans nœud, l'injecteur de Nour permet de tester la partie après MQTT. Les essais sont décrits dans [R2 coupure Internet](resilience/test_R2_coupure_internet.md), [R5 coupure de courant](resilience/test_R5_coupure_courant.md) et [sauvegarde et restauration](resilience/sauvegarde/README.md).

## 9 Dépannage

| Problème | Action |
|---|---|
| SSH ne répond pas | Vérifier l'alimentation, le même réseau, puis essayer l'IP du Pi. |
| SPI absent | Réactiver le SPI et redémarrer. |
| Accès Docker refusé | Se reconnecter après l'ajout au groupe `docker`. |
| Erreur SPI ou reset GPIO | Éteindre, vérifier le HAT, les connexions et `/dev/gpiochip0`. |
| Aucune réponse UDP | Vérifier Gateway Bridge, le port 1700/udp et `127.0.0.1` côté forwarder. |
| Passerelle jamais vue | Comparer l'EUI des logs et celui de ChirpStack. |
| Passerelle vue mais aucune trame | Vérifier la bande matérielle, l'antenne, les canaux et OTAA. |
| Jonction mais pas de `up` | Comparer le profil LoRaWAN, les identifiants et les clés au firmware. |
| Rien dans Node-RED | Vérifier MQTT, les deux modules, `functionGlobalContext.codec` et `sudo docker logs nodered`. |
| Erreur de permission dans `/data` | Vérifier l'UID et les droits de `~/nodered/data` selon le [guide de sauvegarde](resilience/sauvegarde/README.md#1-régler-les-chemins-et-les-droits). |

## Sources

- [Raspberry Pi et accès distant](https://www.raspberrypi.com/documentation/computers/remote-access.html).
- [Docker sur Debian et Raspberry Pi OS 64 bits](https://docs.docker.com/engine/install/debian/).
- [RAKWireless UDP packet forwarder](https://github.com/RAKWireless/udp-packet-forwarder).
- [ChirpStack avec Docker](https://www.chirpstack.io/docs/getting-started/docker.html).
- [Node-RED avec Docker : volume `/data` et droits](https://nodered.org/docs/getting-started/docker).
- [Docker Compose : exécuter une commande dans un conteneur temporaire](https://docs.docker.com/reference/cli/docker/compose/run/).

Mis à jour le 9 décembre 2026 d'après les corrections de l'équipe. Fonctionnement de bout en bout signalé à très courte distance ; portée, réinstallation complète et essais R2/R5 à valider sur matériel. Les captures réelles et la relecture par un autre membre sont suivies dans [images/README.md](images/README.md).
