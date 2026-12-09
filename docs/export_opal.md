# G2 — Format d'export d'alerte vers OPAL

**Objet :** Spécification d'export de l'objet d'alerte (`AL3`) produit par la chaîne de collecte de Rennes vers la plateforme OPAL.  
**Canal retenu dans cette proposition :** Publication **MQTT** (JSON UTF-8).

---

## 1. Principe d'acheminement

Lorsqu'une alerte est levée, maintenue ou levée par le moteur d'alerte (`AL3`), la plateforme de Rennes publie un message JSON sur un topic MQTT dédié consommé par OPAL :

* **Topic :** `opal/v1/stations/<station_id>/alerts`
* **Format :** JSON (`application/json`, encodage UTF-8)
* **QoS :** `1` (*at least once*), combiné à un identifiant unique `alert_event_id` pour garantir l'idempotence côté OPAL.

---

## 2. Schéma de l'objet JSON d'alerte

* `schema_version` (`string`) : version du format d'export (ex. `"1.0"`).
* `alert_event_id` (`string`) : identifiant unique de l'événement (ex. `"stn3-seq164-20261209T143000Z"`).
* `event_state` (`string`) : `"TRIGGERED"` | `"ACTIVE"` | `"RESOLVED"`.
* `severity` (`string`) : `"WARNING"` | `"CRITICAL"`.
* `occurred_at_utc` (`string`) : horodatage UTC de la mesure (`YYYY-MM-DDTHH:MM:SSZ`).
* `station_id` (`string` / `integer`) : identifiant de la station / du nœud (`node_id`).
* `water_level_mm` (`integer`) : hauteur d'eau mesurée en millimètres.
* `threshold_mm` (`integer`) : seuil d'alerte franchi ou évalué en millimètres.
* `battery_v` (`number` | `null`) : tension batterie estimée en volts (`null` si inconnue).
* `seq` (`integer`) : numéro de séquence de la trame associée.
* `details` (`object`) : informations complémentaires (règle déclenchée, persistance atteinte, indicateurs de trame).

---

## 3. Exemple de payload JSON

```json
{
  "schema_version": "1.0",
  "alert_event_id": "stn3-seq164-20261209T143000Z",
  "event_state": "TRIGGERED",
  "severity": "CRITICAL",
  "occurred_at_utc": "2026-12-09T14:30:00Z",
  "station_id": 3,
  "water_level_mm": 1240,
  "threshold_mm": 1200,
  "battery_v": 3.65,
  "seq": 164,
  "details": {
    "rule": "THRESHOLD_PERSISTENCE",
    "persistence": 2,
    "grouped_frame": false
  }
}