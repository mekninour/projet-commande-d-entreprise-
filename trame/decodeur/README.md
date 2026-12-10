# Décodeur de la trame (S1)

**Binôme :** B1 – Nour Mekni

Code JavaScript qui transforme les 12 octets de la trame en valeurs lisibles, conformément au **contrat d'interface v1.3** (`docs/contrat_interface.md`). La même fonction `decodeUplink({ bytes })` sert dans Node-RED (réception S2, qui décode le champ `data` des uplinks ChirpStack) et peut aussi être installée dans ChirpStack (profil de l'appareil → *Codec*), pour lire les mesures décodées dans son onglet *Events*. Ce n'est pas obligatoire.

| Fichier | Rôle |
|---|---|
| `codec.js` | Le décodeur |
| `test_codec.js` | Tests : relit `../exemples/exemples_trames.csv`, puis teste l'interprétation et les trames rejetées |

## Tester

Depuis la racine du dépôt (Node.js requis, aucun paquet à installer) :

```
node trame/decodeur/test_codec.js
```

## Sortie

Avec la trame d'exemple du contrat, `00 03 01 36 82 00 9D 01 05 00 00 00` :

```json
{ "node_id": 3, "water_mm": 310, "water_valid": true, "batt_5mv": 130, "batt_v": 3.15,
  "seq": 157, "status": 1, "alert": true, "seuil_capteur_actif": true,
  "defaut_capteur": false, "mode_eco": false, "batterie_faible": false,
  "mesure_invalide": false, "rattrapage": false, "next_min": 5 }
```

## Règles appliquées (contrat v1.3)

| Champ | Lecture | Cas particulier |
|---|---|---|
| `node_id` | octets 0-1 | 0 → **trame rejetée** (erreur) |
| `water_mm` | octets 2-3, niveau au-dessus du sol | 0xFFFF → `water_valid: false` |
| `batt_v` | 2,50 + octet 4 × 0,005 V | 0xFF → `null` (inconnue) |
| `seq` | octets 5-6 | — |
| `alert` | bit 0 de l'octet 7 (nom gardé pour la chaîne existante) | en v1.3, il signifie « seuil capteur atteint » ; l'alerte de crue est décidée par le moteur |
| `seuil_capteur_actif`, `defaut_capteur`, `mode_eco`, `batterie_faible`, `mesure_invalide`, `rattrapage` | bits 0 à 5 de l'octet 7, chacun lu par masque | bits 6-7 non nuls → avertissement ; bit 4 levé avec un niveau valide → avertissement ; 0xFFFF sans bit 4 (encodeur v1.2) accepté |
| `next_min` | octet 8, minutes avant la prochaine trame | 0xFF → `null` ; 0 → avertissement |
| octets 9-11 | réservés | ignorés (options A et B de la v1.3 non activées, accord de Brest requis) |

Une trame qui n'a pas 12 octets ou dont le `node_id` vaut 0 renvoie une erreur (`errors`). Les incohérences renvoient un avertissement (`warnings`), et la trame reste décodée.

Ce qui n'est **pas** fait ici, mais à la réception (S2) : l'horodatage (règle 4), et la détection des doublons et des pertes à partir de `seq` (règle 5).

Les trames v1.2 restent décodées à l'identique : l'uplink v1.3 ne change que le sens des bits de `status`. S2 transmet tous les bits dans chaque mesure (`pce92/mesures/<n°>`) : la vue technique les affiche (colonnes « Seuil capteur » et « État du nœud »), et le bit `rattrapage` sert à reconnaître les trames réémises (voir `plateforme/flows/README.md`). Ils restent aussi lisibles dans `payload_hex`, enregistré par S3.
