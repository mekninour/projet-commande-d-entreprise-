# Contrat d'interface — trame capteur et downlink (sous-projets A et B)

Transcription de la **proposition v1.3 (novembre 2026)** du contrat d'interface entre le nœud capteur (Brest, sous-projet A) et la chaîne de collecte et supervision (Rennes, sous-projet B). **Le PDF fait foi :** [Contrat_d_interface_v1_3.pdf](Contrat_d_interface_v1_3.pdf). Les points que le contrat ne tranche pas sont listés à part, en fin de document, sans modifier la spécification.

## Principe

Le nœud capteur (Brest) **encode** la trame. La chaîne de collecte (Rennes) la **décode** et développe un **émulateur de nœud** qui génère des trames conformes. La charge utile uplink reste fixe à 12 octets, comme en v1.2.

## Évolutions depuis la v1.2

- **LoRaWAN privé** : nœud en classe A, passerelle, serveur réseau ChirpStack, broker MQTT et Node-RED côté Rennes, à la place du LoRa point à point brut. L'intégrité, l'authentification et le chiffrement sont assurés par LoRaWAN, et les fenêtres d'écoute RX1/RX2 permettent de modifier les seuils à distance (tâche R6).
- **Deux niveaux de seuil** :
  - **seuil capteur** (embarqué) : accélère la cadence d'émission du nœud quand le niveau l'atteint ou le dépasse ;
  - **seuil serveur** (Rennes) : évalué par la plateforme pour déclencher et qualifier les alertes de crue (historique, tendance, persistance, règles par station).
- **Conservation locale et rattrapage étalé (tâche R3)** : si la radio est indisponible, les trames sont gardées dans un tampon côté nœud, puis réémises de façon étalée au retour de la liaison.
- **Absence de downlink** : ne bloque rien. Sans trame descendante, le nœud garde sa configuration et continue son cycle normal.

## Liaison radio

- Topologie : nœud LoRaWAN classe A → passerelle → ChirpStack → chaîne de collecte (Rennes). Le point à point reste limité aux tests ou à un repli ponctuel, et ne fournit pas les fenêtres fPort / RX1-RX2 du downlink.
- Charge utile uplink : 12 octets fixes, big-endian (octet de poids fort en premier).
- Duty cycle : réglementation européenne, bande ISM 863-870 MHz, 1 % de temps d'antenne selon le SF et le temps d'émission.
- Après un uplink, si rien n'est reçu pendant les fenêtres d'écoute, aucune erreur bloquante n'est levée.

## Format de la trame uplink (12 octets, big-endian)

| Champ | Octets | Taille | Type | Description |
|---|---|---|---|---|
| `node_id` | 0–1 | 2 o | uint16 | Identifiant unique du nœud (1–65535). **0 interdit et rejeté** |
| `water_mm` | 2–3 | 2 o | uint16 | Hauteur d'eau en mm : `max(0, D_sol − d_mesurée)`. `0xFFFF` = mesure invalide |
| `batt_5mv` | 4 | 1 o | uint8 | Tension batterie : `V = 2,50 + n × 0,005` (2,50 V à 3,77 V). `0xFF` = inconnue |
| `seq` | 5–6 | 2 o | uint16 | Compteur incrémental modulo 65536 |
| `status` | 7 | 1 o | uint8 | Champ de bits d'état (voir plus bas) |
| `next_min` | 8 | 1 o | uint8 | Durée estimée en minutes avant le prochain envoi (1–254). `0xFF` = inconnue |
| `reserved` | 9–11 | 3 o | uint8[3] | Émis à `0x00` par défaut, ignorés en réception (voir options A et B) |

```
octet :   0    1  |  2    3  |    4     |  5    6  |   7    |    8     |  9  10  11
champ :  node_id  | water_mm | batt_5mv |   seq    | status | next_min |  reserved
```

## Octet `status` (octet 7)

| Bit | Masque | Nom | Signification |
|---|---|---|---|
| 0 | `0x01` | `seuil_capteur_actif` | La hauteur atteint ou dépasse le **seuil capteur** embarqué (cadence d'émission accélérée) |
| 1 | `0x02` | `defaut_capteur` | Le capteur ne répond pas ou renvoie une valeur invalide (optionnel selon l'implémentation ESP32 ; les valeurs aberrantes filtrées localement ne déclenchent pas d'émission) |
| 2 | `0x04` | `mode_eco` | Nœud en basse consommation (ex. tension < 3,00 V ; optionnel) |
| 3 | `0x08` | `batterie_faible` | Tension sous le seuil de batterie faible (ex. < 3,20 V avec hystérésis ; optionnel) |
| 4 | `0x10` | `mesure_invalide` | La mesure courante vaut `0xFFFF` (notamment capteur muet prolongé) |
| 5 | `0x20` | `rattrapage` | Trame issue du tampon de rattrapage différé (R3) : l'ordre d'arrivée peut être décalé, et `next_min` reflète la cadence courante du nœud |
| 6–7 | `0x40`, `0x80` | réservés | Émis à 0 en v1.3 |

**Seuil capteur et seuil serveur** : le bit 0 dit seulement que le nœud est passé en régime actif. L'alerte de crue est décidée **côté Rennes** par le moteur d'alerte, sur les données reçues (cohérence, tendance, règles par site).

## Octets réservés 9–11 : deux options proposées à Brest

Par défaut, les octets 9 à 11 restent à `0x00` et sont ignorés en réception (compatibilité avec la v1.2). Pour le rattrapage (R3), deux usages sont proposés :

- **Option A — âge de la mesure (recommandée pour R3)** : quand le bit `0x20` (rattrapage) vaut 1, les octets 9–10 (uint16 big-endian) donnent l'**ancienneté de la mesure en minutes** depuis son acquisition (0–65534 min, soit jusqu'à 45 jours ; `0xFFFF` = inconnue) ; l'octet 11 reste à `0x00`. La chaîne de collecte peut ainsi replacer la mesure à son instant réel. Hors rattrapage, les octets 9–11 restent à `0x00`.
- **Option B — regroupement de mesures (proposition L1)** : en régime nominal, les octets 9–11 (int8[3]) portent les écarts en cm signés (bornés à [−127, +127] ; −128 = mesure absente) entre chacune des 3 mesures valides précédentes et la mesure courante.

**Règle de gouvernance** : l'activation de l'une ou l'autre option (ou d'un mode mixte selon le bit `0x20`) demande un accord explicite entre Brest et Rennes avant déploiement.

## Trame downlink (tâche R6)

Mise à jour du seuil capteur à distance, dans les fenêtres RX1/RX2 de la classe A.

- **fPort = 10**, dédié à la configuration (distinct de la télémétrie).
- **Confirmed downlink** recommandé, pour vérifier que le nœud a bien reçu la consigne.

| Champ | Octet | Taille | Type | Description |
|---|---|---|---|---|
| `type_cmd` | 0 | 1 o | uint8 | `0x01` = mise à jour du seuil capteur (mm) ; autres valeurs rejetées |
| `valeur` | 1–2 | 2 o | uint16 | Valeur cible, big-endian (0–65534). `0xFFFF` = désactiver / réinitialiser |
| `flags_cmd` | 3 | 1 o | uint8 | Bit 0 (`0x01`) = appliquer immédiatement ; bits 1–7 réservés (0) |

Exemple : seuil capteur à 450 mm (`0x01C2`), appliqué immédiatement :

```
01 01 C2 01
```

Traitement côté nœud :

1. Vérifier la réception sur fPort 10, une taille exacte de 4 octets et une valeur valide.
2. Mettre à jour le seuil capteur en mémoire (et en mémoire non volatile pour le garder après une veille ou un redémarrage).
3. Sans downlink reçu, continuer normalement sans bloquer le cycle.

## Points ouverts (non tranchés par la v1.3)

| N° | Point | Hypothèse de travail de l'équipe B | À trancher par |
|---|---|---|---|
| 1 | Usage des octets 9–11 : option A, option B ou mode mixte | Octets émis à `0x00` et ignorés tant que Brest n'a pas validé | Brest et Rennes |
| 2 | Bits 1 à 3 optionnels selon l'implémentation ESP32 | Les décoder s'ils sont présents, sans en dépendre | Brest |
| 3 | Statut du document : « proposition » | Le décodeur (`trame/decodeur/codec.js`) et l'émulateur sont encore en v1.2 (bit 0 = alerte ≥ 300 mm, bits 1–7 à 0) : à migrer | Validation par Brest |
