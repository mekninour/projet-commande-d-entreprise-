# Préparation du Raspberry Pi

Référence du guide : Raspberry Pi 4, Raspberry Pi OS Lite 64 bits, utilisateur `opal`, nom d'hôte `opal`. L'adresse IP dépend du réseau ; `opal.local` évite de la recopier si le réseau autorise mDNS.

Dans Raspberry Pi Imager, choisir le système, puis configurer le nom d'hôte, l'utilisateur, le réseau et SSH avant d'écrire la carte SD. Le mot de passe se saisit dans Imager et ne se met pas dans le dépôt.

Après connexion, activer le SPI avec `sudo raspi-config nonint do_spi 0`, puis redémarrer. Le fichier `config.txt` peut être dans `/boot/firmware/` sur les versions récentes ; `raspi-config` évite de dépendre de son emplacement.

Les étapes, commandes et résultats attendus sont dans [le guide principal](../README.md).
