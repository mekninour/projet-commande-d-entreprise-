# Tâche R6 — Modification des seuils à distance

## 1. Contexte et besoin

La mise à jour dynamique des seuils a été demandée par le client (12/10). Côté serveur (Rennes), le dispositif est déjà en place puisque les fichiers de seuils sont relus à chaque mesure. Côté capteur (Brest), le contrat v1.2 prévoyait initialement que le nœud n'écoute pas, et la proposition v1.3 introduit désormais un mécanisme *downlink* dédié sur `fPort = 10` (trame courte de 4 octets *big-endian* pour mettre à jour le seuil capteur local).

## 2. Principe technique en LoRaWAN Classe A

En LoRaWAN Classe A, le nœud capteur est par défaut endormi et n'ouvre des fenêtres d'écoute (*RX1*, puis *RX2* si nécessaire) qu'à la suite de chaque trame *uplink* émise.

* Le serveur réseau (ChirpStack) / la chaîne applicative peut placer une trame *downlink* de 4 octets (`type_cmd`, `valeur` sur 2 octets, `flags_cmd`) sur `fPort = 10` dans la file associée au nœud.
* Lorsque le nœud émet un *uplink*, il écoute durant la fenêtre prévue : s'il reçoit une trame valide sur `fPort = 10`, il met à jour son seuil capteur local (et le persiste si demandé/prévu) ; s'il ne reçoit rien, il poursuit son cycle nominal sans blocage.

## 3. Ce que cela demanderait côté Brest

* **Pile radio et décodage applicatif :** activer l'écoute *downlink* en Classe A (via la pile radio retenue, ex. RadioLib/LoRaWAN), filtrer `fPort = 10` et vérifier la longueur exacte (4 octets) ainsi que la validité des champs (`type_cmd = 0x01`, plage de `valeur`, gestion de `0xFFFF` pour réinitialisation/désactivation).
* **Gestion mémoire et veille profonde :** mettre à jour le seuil actif en RAM et décider d'une sauvegarde en mémoire non volatile (NVS / EEPROM / Flash) afin de conserver la consigne après un *deep sleep* ou un redémarrage.
* **Non-blocage et résilience :** garantir qu'en l'absence de *downlink* ou en cas de trame invalide/non pertinente, le cycle de mesure et d'émission continue normalement.
* **Acquittement :** gérer le *confirmed downlink* si retenu pour fiabiliser la prise en compte de la consigne côté supervision.

## 4. Impact énergétique

* **Ouverture des fenêtres RX1 / RX2 :** l'écoute *downlink* après chaque *uplink* ajoute un surcoût énergétique modéré mais récurrent, lié au réveil radio et au temps d'écoute (notamment si *RX2* est sollicitée ou si le *duty cycle* / la politique réseau retarde ou répète les envois).
* **Écriture en mémoire non volatile :** écrire en mémoire persistante à chaque *downlink* coûte un peu d'énergie et d'usure mémoire, mais reste très ponctuel si les changements de seuils sont rares (quelques fois par saison ou par épisode).
* **Bilan :** l'impact reste maîtrisé en régime normal (surtout si l'intervalle d'émission n'est pas trop court), mais il doit être pris en compte dans le budget énergétique global du nœud sur batterie.

## 5. Recommandation

* **Retenir le principe dans le contrat v1.3 comme fonction optionnelle / pilotée par besoin**, avec un comportement strictement non bloquant en l'absence de trame descendante.
* **Prioriser d'abord la stabilisation de la liaison LoRaWAN et du rattrapage R3** (et la cohérence du mode radio côté Brest) avant d'ajouter de la complexité firmware sur le traitement des *downlinks* et la persistance locale.
* **Limiter les mises à jour de seuils à des cas ciblés** (ajustement saisonnier ou paramétrage fin d'une station) plutôt qu'à un pilotage haute fréquence, en réservant la logique d'alerte complexe et multi-critères côté serveur à Rennes.

## 6. Réalisation (décembre 2026)

Le principe ci-dessus est réalisé côté Rennes, pour l'émulateur LoPy4 et la plateforme : lecture du message sur le LoPy4, enregistrement du seuil en mémoire non volatile, page Node-RED pour saisir le seuil et suivre l'accusé de ChirpStack. Détails, choix à valider par Brest et essais restant à faire sur le matériel : [`emulateur/r6_seuil_distance/README.md`](../emulateur/r6_seuil_distance/README.md).
