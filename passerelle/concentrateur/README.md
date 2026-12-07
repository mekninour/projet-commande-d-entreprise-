# Concentrateur RAK5146

Le fichier `compose.yaml` est destiné au Raspberry Pi 4 avec un RAK5146 SPI EU868 et un Pi HAT. Le concentrateur transmet vers le Gateway Bridge local sur UDP 1700. La version 2.4.9 est celle indiquée dans les logs du Pi du 15 novembre.

Le plan radio EU868 est un réglage logiciel. Il ne change pas les filtres ni l'antenne d'un module CN470. La réception réelle avec le matériel actuel doit être vérifiée séparément.

Installation et vérifications : voir [le guide](../README.md). Le fichier est copié dans `~/lora-forwarder/compose.yaml` avant utilisation.

Référence : [RAKWireless UDP packet forwarder](https://github.com/RAKWireless/udp-packet-forwarder), révision consultée `4a1772ea5a75a38a55224b47c2637f1c27b2f86b`.
