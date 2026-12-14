# Contrat d'interface v1.5 — trame capteur et message descendant (sous-projets A et B)

**Version 1.5 du 13/12/2026.** Elle reprend la **v1.4 de Brest** ([OPALNODE_Contrat_Interface_v1.4.pdf](OPALNODE_Contrat_Interface_v1.4.pdf), 07/12/2026) pour tout ce que produit le nœud capteur. Elle ajoute deux **extensions de Rennes**, que le nœud de Brest peut ignorer : le bit de rattrapage (`0x40`) et le message descendant de configuration (fPort 10). Validée par l'équipe de Rennes ; **signature de Brest à obtenir**. La v1.3 précédente reste lisible : [Contrat_d_interface_v1_3.pdf](Contrat_d_interface_v1_3.pdf).

**Ce qui a changé depuis la v1.3** : batterie en pas de 10 mV depuis 1,70 V ; bits d'état de Brest (`0x08` mode éco, `0x10` trame groupée, `0x20` défaut radio, `0x80` défaut SD) ; rattrapage déplacé de `0x20` à `0x40` ; trame groupée du mode éco (4 relevés, saut de `seq` de 4) ; `next_min` = délai de réveil ; uplink sur fPort 1.

**Où c'est codé chez Rennes** : décodeur `trame/decodeur/codec.js` ; réception et contrôle du `seq` `plateforme/flows/s2_reception.json` ; capteur muet `plateforme/config/moteur_alerte.py` ; tampon de rattrapage `emulateur/include/rattrapage_r3.h` ; programmes LoPy4 `emulateur/`.

## 1 Transport

LoRaWAN 1.0.4, classe A, OTAA, EU868. Uplink sur **fPort 1**, 12 octets big-endian, CRC radio actif. Downlink de configuration sur **fPort 10** (extension, §2.6). Aucune erreur sans downlink.

## 2 Trame montante (12 octets) : v1.4 inchangée

| Champ | Octets | Type | Règle |
|---|---|---|---|
| `node_id` | 0-1 | uint16 | 1 à 65535 ; 0 rejeté |
| `water_mm` | 2-3 | uint16 | hauteur au-dessus du sol en mm ; `0xFFFF` = invalide |
| `batt_10mv` | 4 | uint8 | V = 1,70 + n × 0,010 (1,70 à 4,25 V) ; `0xFF` = inconnue, pas « vide » |
| `seq` | 5-6 | uint16 | +1 par relevé journalisé ; saut de 4 normal en trame groupée |
| `status` | 7 | uint8 | §2.3 |
| `next_min` | 8 | uint8 | délai de réveil (1 à 254 min) ; `0xFF` = indisponible |
| `reserved` | 9-11 | 3 octets | §2.4 |

## 3 Octet `status` (masques, chaque bit indépendant)

| Masque | Nom | Origine | V1 |
|---|---|---|---|
| `0x01` | alerte seuil (seuil du nœud) | v1.4 | émis |
| `0x02` | mesure indisponible | v1.4 | émis |
| `0x04` | libre | v1.4 | 0, ignoré |
| `0x08` | mode éco | v1.4 | émis |
| `0x10` | trame groupée | v1.4 | émis |
| `0x20` | défaut radio | v1.4 | affecté, émission V2 |
| `0x40` | **rattrapage** : trame renvoyée depuis le tampon du nœud après une coupure radio, avec son `seq` d'origine | **extension Rennes** | émis par l'émulateur Rennes ; V2 pour Brest |
| `0x80` | défaut SD | v1.4 | affecté, émission V2 |

## 4 Octets 9-11

| Cas | Contenu |
|---|---|
| trame simple | `00 00 00` |
| trame groupée (`0x10`, toujours avec `0x08`) | `reserved[k] = (Lk − L4) / 10`, int8 en cm, arrondi au cm ; L4 = `water_mm` (v1.4 §7) |
| rattrapage (`0x40`) | `00 00 00` en V1 (l'heure d'origine de la mesure est une évolution V2) |

Une trame ne peut pas être à la fois groupée et de rattrapage.

## 5 Règles de réception côté Rennes (v1.4 §10, complétées)

1. Rejeter une trame qui ne fait pas 12 octets ou dont `node_id` = 0.
2. Bit `0x02` : « mesure indisponible », aucune alerte de crue, même si le bit `0x01` est présent.
3. Bit `0x10` : vérifier le bit `0x08` et un `water_mm` valide, reconstruire L1 à L3, les dater à −3, −2, −1 × `next_min`, et compter 4 relevés. Sinon, journaliser l'anomalie et ignorer le groupement.
4. `seq` : un saut de 4 sur une trame groupée est normal (relevés `seq − 3` à `seq − 1`) ; un doublon ne crée pas de relevé.
5. Bit `0x40` : la trame est une ancienne mesure ; elle n'est jamais prise pour la mesure actuelle et ne déclenche pas d'alerte nouvelle.
6. Bits `0x20` ou `0x80` : journaliser l'incident sans rejeter la mesure.
7. Capteur muet : en mode éco (bit `0x08`), la trame suivante est attendue après 4 × `next_min`.
8. Horodatage à la réception, en UTC.

## 6 Extension Rennes : message descendant (fPort 10, 4 octets)

Repris de la v1.3, **optionnel pour le nœud de Brest** (qui règle aujourd'hui son seuil par USB) : `type_cmd` (`0x01` = seuil du nœud en mm) · `valeur` sur 2 octets (`0xFFFF` = désactiver) · `flags_cmd` (bit 0 = appliquer tout de suite). Exemple, 450 mm tout de suite : `01 01 C2 01`. Confirmed downlink recommandé. Le nœud vérifie fPort 10 et 4 octets exactement ; sans message, il continue.

## 7 Trames de test communes (v1.4 §9)

| Cas | Trame |
|---|---|
| alerte, 310 mm, 3,15 V, seq 157 | `00 03 01 36 91 00 9D 01 05 00 00 00` |
| mesure indisponible | `00 03 FF FF 91 00 9D 02 05 00 00 00` |
| mode éco calme, 980 mm, seq 158 | `00 03 03 D4 91 00 9E 08 05 00 00 00` |
| trame groupée : 980, 1010, 1050, 1100 mm, seq 160 | `00 03 04 4C 91 00 A0 18 05 F4 F7 FB` |
| rattrapage (extension Rennes), seq 150 renvoyé | `00 03 01 2C 91 00 96 40 05 00 00 00` |
