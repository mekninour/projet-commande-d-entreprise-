# Installer la passerelle LoRaWAN

Ce guide permet de reconstruire la passerelle du projet PCE 92 à partir d'une carte SD vide. Il couvre le Raspberry Pi, le RAK5146 SPI, le packet forwarder et ChirpStack. La plateforme Node-RED est installée ensuite avec [le guide de Nour](../plateforme/INSTALLATION.md).

Les commandes utilisent l'utilisateur `opal` et le nom d'hôte `opal`. Si un autre compte a été choisi, adapter ces noms. Les commandes pour le Pi se lancent dans sa session SSH.

## 1 Matériel et limites

Prévoir un Raspberry Pi 4 avec alimentation, une carte microSD de 32 Go ou plus, un RAK5146 SPI avec Pi HAT, une antenne adaptée et un câble u.FL vers SMA. Un PC prépare la carte ; Internet sert aux téléchargements. La validation radio demande aussi un nœud LoRaWAN avec ses identifiants OTAA.

Ne jamais alimenter le RAK sans son antenne. Couper l'alimentation du Pi avant de monter le HAT ou de toucher au connecteur u.FL.

Le matériel reçu est une variante CN470, avec une antenne 470–510 MHz. Les logs du 15 novembre montrent un démarrage en `cn_470_510`, sans trame reçue. Ils ne prouvent pas une réception EU868. Le réglage `BAND` ne remplace ni les filtres radio ni l'antenne. Pour un déploiement EU868, retenir un RAK5146 **SPI EU868** avec une antenne 868 MHz. La compatibilité et la portée du matériel actuel restent à mesurer.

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

![Session utilisée sur le Pi](images/01_session_pi.png)

Relevé du journal du 15 novembre, remis en page. Les captures d'Imager et de l'heure seront ajoutées lors de la prochaine installation.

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

![SPI et GPIO reconnus dans les anciens logs](images/02_spi_gpio.png)

Le relevé établit que le SPI et le reset GPIO ont été utilisés le 15 novembre. La capture de `ls -l` reste à ajouter.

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

Résultat attendu : le client et le serveur Docker répondent, Compose affiche sa version et le dépôt existe. Pendant la relecture, sélectionner `passerelle-doc` si cette branche a été publiée.

![Conteneur démarré lors de la première installation](images/03_forwarder_demarre.png)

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

![Configuration vérifiée sur PC](images/04_configuration_PC.png)

Ce relevé correspond à la vérification statique des deux fichiers Compose et du script d'initialisation sur PC. Le démarrage réel de ChirpStack sur le Pi reste à vérifier.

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

![Démarrage observé du concentrateur en CN470](images/05_demarrage_radio.png)

Le relevé montre le démarrage du 15 novembre en CN470. Ajouter la capture EU868 après vérification sur matériel compatible.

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

![État radio observé avant les premiers essais](images/06_absence_trames.png)

Ce journal indique zéro paquet reçu et aucune réponse du serveur à cet instant. Les captures de la passerelle en ligne et du premier `up` restent à produire ; voir [images/README.md](images/README.md).

## 8 Installer la plateforme et préparer les essais

Suivre [plateforme/INSTALLATION.md](../plateforme/INSTALLATION.md) pour Node-RED, SQLite, le moteur et les tableaux de bord. Tout reste sur le même Pi.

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
| Rien dans Node-RED | Suivre le diagnostic du guide plateforme et regarder MQTT. |

## Sources

- [Raspberry Pi et accès distant](https://www.raspberrypi.com/documentation/computers/remote-access.html).
- [Docker sur Debian et Raspberry Pi OS 64 bits](https://docs.docker.com/engine/install/debian/).
- [RAKWireless UDP packet forwarder](https://github.com/RAKWireless/udp-packet-forwarder).
- [ChirpStack avec Docker](https://www.chirpstack.io/docs/getting-started/docker.html).

Rédigé le 26 novembre 2026. Les relevés du 15 novembre sont des observations antérieures ; les étapes radio EU868, les captures manquantes et la relecture par Nour ou Brahima seront complétées lors de la séance matérielle.
