# G1 — Intégration et validation avec Brest (OPALimpact)

**Référence contrat :** OPALNODE — Contrat d'interface Trame capteur v1.4 (7 décembre 2026)  
**Périmètre recadré :** Validation formelle du contrat d'interface et test par injection de trames réelles en hexadécimal fournies par Brest côté chaîne de collecte Rennes.

---

## 1. Périmètre retenu pour G1

Plutôt qu'un raccordement matériel direct complexe en amont, l'intégration G1 se concentre sur deux points concrets :
1. **Valider formellement le contrat d'interface** (v1.4 / évolutions associées) entre Brest (Sous-projet A) et Rennes (Sous-projet B).
2. **Récupérer des trames réelles en hexadécimal auprès de Brest** afin de les injecter dans notre chaîne / banc de test côté Rennes pour vérification (même si le décodage est déjà aligné sur la spécification).

---

## 2. Points clés du contrat v1.4 à valider formellement

* **Charge utile et transport :** Trame applicative de 12 octets en *big-endian*, transportée en LoRaWAN 1.0.4 Classe A, OTAA, EU868, sur `fPort = 1` (CRC radio actif).
* **Champs principaux :**
  * `node_id` (octets 0–1, `uint16`, `1..65535`, `0` interdit).
  * `water_mm` (octets 2–3, `uint16`, hauteur d'eau en mm ; `0xFFFF` = mesure invalide).
  * `batt_10mv` (octet 4, `uint8`, pas de `10 mV` avec décalage `1,70 V`, plage `1,70–4,25 V`, `0xFF` = inconnue).
  * `seq` (octets 5–6, `uint16` continu modulo `65536`, avec sauts possibles en mode groupé).
  * `status` (octet 7, `uint8` décodé bit à bit par masques : alerte `0x01`, indisponible `0x02`, mode éco `0x08`, trame groupée `0x10`, défaut radio `0x20`, défaut SD `0x80` ; bits `0x04` et `0x40` libres/ignorés).
  * `next_min` (octet 8, `uint8`, délai de veille en minutes `1..254`, `0xFF` = indisponible/hors plage).
  * `reserved` (octets 9–11, `0x00` par défaut ou écarts signés en cm sur 3 octets en trame groupée mode éco).
* **Éléments renvoyés en V2 :** Horodatage embarqué, renvoi différé stocké avec RTC et activation complète des bits de défaut (`0x20` / `0x80`) restent hors périmètre V1.

---

## 3. Procédure de test par injection de trames hexa (Brest -> Rennes)

1. **Collecte des trames côté Brest :** Récupérer auprès de Brest des exemples de trames réelles en hexadécimal (12 octets, ex. trame nominale, dépassement de seuil, mode éco / trame groupée, batterie).
2. **Injection côté Rennes :** Injecter ces charges utiles hexadécimales dans la chaîne de décodage / l'émulateur / les tests de réception.
3. **Vérifications attendues :**
   * Acceptation des trames valides de 12 octets avec `node_id != 0` et rejet des trames mal formées.
   * Décodage exact de `water_mm`, `batt_10mv` (`1,70 V + n * 0,01 V`), `seq` et `next_min`.
   * Interprétation correcte de `status` par masques de bits (et reconstruction des relevés si le bit trame groupée `0x10` est actif).
   * Absence d'alerte abusive sur mesure invalide (`0xFFFF` / bit `0x02`) ou trame en retard.