# PCE 92 — Chaîne de données & résilience pour la surveillance des crues

Projet Commande Entreprise n°92, IMT Atlantique (campus de Rennes, FISE, 2026-2027), pour **OPALimpact**.

Ce dépôt contient le code et la documentation technique du **sous-projet B** : la chaîne de données qui va du nœud capteur jusqu'au tableau de bord et aux alertes. Le nœud capteur réel est développé à Brest (sous-projet A). Les deux équipes sont reliées par un [contrat d'interface](docs/contrat_interface.md) : une trame de 12 octets en LoRaWAN, et un message descendant de 4 octets pour la configuration (v1.5, qui reprend la v1.4 de Brest).

Enjeu central : **mesurer le gain** d'une transmission optimisée (moins de trames, même information, alerte sans retard) pour préserver l'autonomie des capteurs.

## Architecture

```
 Émulateur de nœud ──LoRaWAN 868 MHz──► Passerelle Raspberry Pi ──► ChirpStack ──MQTT──► Node-RED ──► tableaux de bord
 LoPy4 (ESP32,                          + concentrateur RAK5146      (Docker)              │  S2 réception, S3 SQLite
 MicroPython)                                                                              ├─► moteur d'alerte (Python)
 ou banc PC (C++)                                                                          └─► relais OPAL (export des alertes, file d'attente)
```

Tout tourne sur le Raspberry Pi, sans Internet : la passerelle continue de recevoir, stocker, alerter et afficher pendant une coupure, puis renvoie les alertes en attente au retour de la connexion.

## Par où commencer

| Je veux… | Lire |
|---|---|
| Comprendre la trame et le message descendant | [`docs/contrat_interface.md`](docs/contrat_interface.md) (v1.5 ; source : [v1.4 de Brest](docs/OPALNODE_Contrat_Interface_v1.4.pdf)) |
| Installer la passerelle à partir d'une carte SD vide | [`passerelle/README.md`](passerelle/README.md) |
| Installer la plateforme (Node-RED, moteur d'alerte) sur le Pi | [`plateforme/INSTALLATION.md`](plateforme/INSTALLATION.md) |
| Sauvegarder et restaurer le Pi | [`passerelle/resilience/sauvegarde/README.md`](passerelle/resilience/sauvegarde/README.md) |
| Changer un seuil ou un réglage d'alerte sans toucher au code | [`plateforme/config/PARAMETRES.md`](plateforme/config/PARAMETRES.md) |
| Utiliser les tableaux de bord | [`docs/utilisateur.md`](docs/utilisateur.md) (manuel utilisateur), [`plateforme/dashboards/README.md`](plateforme/dashboards/README.md) (technique) |
| Envoyer des trames de test sans radio | [`plateforme/injecteur/README.md`](plateforme/injecteur/README.md) |
| Rejouer une crue et compter les trames (banc PC) | [`emulateur/README.md`](emulateur/README.md) |
| Mettre l'émulateur sur la carte LoPy4 | [`emulateur/lopy4/README.md`](emulateur/lopy4/README.md) |
| Voir les crues utilisées | [`donnees/README.md`](donnees/README.md) |
| Brancher la chaîne sur OPAL | [`docs/export_opal.md`](docs/export_opal.md), [`plateforme/pi-nodered/relais_opal/README.md`](plateforme/pi-nodered/relais_opal/README.md) |
| Intégrer le capteur de Brest | [`docs/integration_brest.md`](docs/integration_brest.md) |
| Se former à ChirpStack | [`docs/formations/`](docs/formations/) |

## État des briques (13/12/2026)

| Brique | État | Preuve |
|---|---|---|
| Trame : encodeur C, décodeur ChirpStack (v1.5, trames groupées comprises) | fait | `trame/decodeur/test_codec.js` : 23 tests |
| Émulateur, banc PC : 4 modes, compteurs, 11 crues | fait | `emulateur/resultats/` |
| Émulateur sur LoPy4, relié à la vraie chaîne | fait | [essai M2](emulateur/essai_m2_materiel/README.md) : mêmes nombres de trames que le PC |
| Passerelle RAK5146 + ChirpStack | fait, **courte portée seulement** | [`passerelle/README.md`](passerelle/README.md) (antenne et filtres non adaptés au 868 MHz, portée non mesurée) |
| Node-RED : réception, contrôle des trames perdues et doublons, stockage | fait | `plateforme/flows/test_s2.js` : 53 tests (trames groupées v1.5 comprises) |
| Moteur d'alerte : seuil, montée rapide, anticipation, capteur muet | fait | `plateforme/config/test_*.py` |
| Tableaux de bord : vue simple et vue technique | fait | captures des essais R2 et R5 |
| R2 coupure d'Internet : continuité locale et rattrapage | réussi | [R2](passerelle/resilience/essai_R2_coupure_internet/README.md), [rattrapage](passerelle/resilience/essai_R2_coupure_internet/rattrapage/README.md) (vers un serveur de test : l'adresse d'OPAL n'est pas connue) |
| R3 tampon côté nœud | banc PC ; bit `rattrapage` levé depuis le 13/12 (anomalie A7), `0x40` depuis le contrat v1.5 | `emulateur/src/rattrapage_r3.cpp`, test TI6 22/22 |
| R4 perte radio sur la carte | programmes prêts (LoPy4 et ESP32) et testés sur PC ; **essai sur la carte à faire** | [`emulateur/essai_r4/`](emulateur/essai_r4/test_R4_perte_radio.md) |
| R5 coupure de courant du Pi | réussi | [R5](passerelle/resilience/essai_R5_coupure_courant/README.md) |
| Sauvegarde et restauration | testé sur PC | [`resultats_test_PC.md`](passerelle/resilience/sauvegarde/resultats_test_PC.md) |
| R6 seuil du capteur changé à distance | fait (LoPy4 + Node-RED), testé sur PC ; **essai sur la carte à faire** | [`docs/documentation_r6.md`](docs/documentation_r6.md), [`emulateur/r6_seuil_distance/`](emulateur/r6_seuil_distance/README.md) |
| Export des alertes vers OPAL (G2) | fait | `plateforme/pi-nodered/relais_opal/` : 12 tests |
| Consommation réelle (M5) | protocole prêt, mesures pas faites | [`mesures/consommation/`](mesures/consommation/README.md) |

Les seuils fournis (`plateforme/config/seuils.csv`) sont des **seuils de démonstration**, pas des références hydrologiques : OPALimpact doit les remplacer par les seuils réels de chaque site.

## Organisation du dépôt

| Dossier | Contenu |
|---|---|
| [`trame/`](trame/) | Encodeur et décodeur de la trame de 12 octets, exemples de trames partagés |
| [`emulateur/`](emulateur/) | Banc PC (C++) et code de la carte LoPy4 : rejeu des crues, modes d'émission, compteurs, tampon côté nœud |
| [`passerelle/`](passerelle/) | Raspberry Pi, concentrateur RAK, ChirpStack, sauvegarde, essais de coupure |
| [`plateforme/`](plateforme/) | Flux Node-RED, stockage, moteur d'alerte, injecteur de trames, tableaux de bord, relais OPAL, déploiement Docker sur le Pi |
| [`donnees/`](donnees/) | 11 crues Vigicrues nettoyées et leur format |
| [`mesures/`](mesures/) | Protocole et outils de mesure de la consommation |
| [`docs/`](docs/) | Contrat d'interface, fiches R6, G1, G2, formations |

Les documents de gestion de projet (comptes rendus, livrables, rapport) sont dans le dossier partagé de l'équipe. Ce dépôt ne contient que le code et la documentation technique. **Aucune clé ni aucun mot de passe** ne doit y être ajouté (`secrets.py`, `secrets.h`, `.env` sont ignorés par Git).

## Équipe

| Binôme | Membres | Lead |
|---|---|---|
| B1 Passerelle & plateforme | Nour Mekni, Mohamed Amine Dahbi | Nour Mekni |
| B2 Contrat, alertes & analyse | Sasha Le Roux, Gaetan Boulard | Sasha Le Roux |
| B3 Émulateur & campagnes | Brahima Diarrassouba, Mathéo Vignaud | Brahima Diarrassouba |

Chef de projet : Mathéo Vignaud. Tuteurs : Renzo Navas, Alexander Pelov.

## Récupérer le dépôt

```bash
git clone https://github.com/mekninour/projet-commande-d-entreprise-.git
cd projet-commande-d-entreprise-
```

La version présentée à la recette du 17/12/2026 porte le tag `v1.0-recette`. Pour contribuer, lire [CONTRIBUTING.md](CONTRIBUTING.md).

## Licence

À valider avec OPALimpact. Proposition de l'équipe : Apache-2.0 ou MIT pour le code, CC BY 4.0 pour la documentation. Tant que ce choix n'est pas fait, aucune licence n'est accordée.
