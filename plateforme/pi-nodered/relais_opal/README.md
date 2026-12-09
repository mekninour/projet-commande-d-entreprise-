# Relais OPAL : envoi différé des alertes (G2)

Le relais envoie vers l'extérieur les alertes du moteur, au format de `docs/export_opal.md` (G2). Il garde ces alertes en file d'attente tant que l'extérieur est injoignable, par exemple pendant une coupure d'Internet. Au retour de la connexion, il les envoie dans l'ordre (essai R2).

```
moteur ──► pce92/alertes/<node_id> ──► relais ──► file d'attente ──► serveur MQTT extérieur
S2     ──► pce92/mesures/<node_id> ──┘ (seq, batterie)  (SQLite)      opal/v1/stations/<id>/alerts
```

## Fonctionnement

1. Le relais écoute `pce92/alertes/+` et `pce92/mesures/+` sur le Mosquitto du Pi. Il ouvre une session persistante : si le relais est arrêté, Mosquitto garde les alertes pour lui.
2. Chaque objet AL3 du moteur est converti au format G2 :
   - `alerte` alors que l'état précédent n'était pas `alerte` : `TRIGGERED` ;
   - `alerte` après `alerte` : `ACTIVE` ;
   - `normal` après `alerte` : `RESOLVED` ;
   - les autres cas (`normal` après `normal`, `muet`) ne sont pas exportés.

   Le `seq` et la batterie ne figurent pas dans l'objet AL3. Le relais les prend dans la mesure de S2 qui a la même heure de réception. `severity` vaut `CRITICAL` si la hauteur atteint le seuil, sinon `WARNING` (alerte de montée rapide sous le seuil). `alert_event_id` = `stn<node>-seq<seq>-<heure>`.
3. L'alerte est enregistrée dans `/data/export_opal.db` (table `envois`), en même temps que le dernier état du nœud (table `etats`). La file et les états sont donc conservés si le relais ou le Pi redémarre. Une alerte retenue par Mosquitto, rejouée à la reconnexion, n'est pas mise deux fois en file (`alert_event_id` unique).
4. Les alertes partent une par une, de la plus ancienne à la plus récente, en QoS 1. Une alerte n'est marquée envoyée (`envoye_a`) qu'après l'accusé de réception du serveur. Si la connexion tombe avant l'accusé, paho renvoie l'alerte à la reconnexion.

QoS 1 veut dire « au moins une fois ». Une alerte peut donc arriver deux fois, par exemple quand une connexion coupée livre encore ses derniers paquets. Comme le prévoit G2, le destinataire l'écarte grâce à `alert_event_id`.

## Réglages

Variables d'environnement, dans `docker-compose.yml` (service `relais-opal`) :

| Variable | Défaut | Rôle |
|---|---|---|
| `OPAL_HOTE`, `OPAL_PORT` | `localhost`, `18830` | serveur MQTT extérieur. **À remplacer par celui d'OPAL** quand OPALimpact le donnera |
| `OPAL_UTILISATEUR`, `OPAL_MOT_DE_PASSE` | vides | identifiants, si le serveur en demande (ne pas les mettre dans Git) |
| `OPAL_PREFIXE` | `opal/v1/stations` | début du topic (G2) |
| `LOCAL_HOTE`, `LOCAL_PORT` | `localhost`, `1883` | Mosquitto du Pi |
| `FILE_ATTENTE` | `/data/export_opal.db` | file d'attente |
| `KEEPALIVE_S` | `20` | délai de détection d'une connexion morte (environ 1,5 fois cette valeur) |

TLS n'est pas encore géré : il faudra l'ajouter (`tls_set`) si le serveur d'OPAL l'exige.

## Installation sur le Pi

```sh
mkdir -p ~/nodered/relais_opal
# copier relais_opal.py dans ~/nodered/relais_opal/, et docker-compose.yml dans ~/nodered/
cd ~/nodered && sudo docker compose up -d relais-opal
sudo docker logs -f relais-opal
```

Le relais utilise l'image du moteur (`opal/moteur-alerte:local` : Python 3.12 et paho-mqtt 1.6).

## Serveur de test (en attendant OPAL)

`recepteur_test.py` est un serveur MQTT minimal, sans dépendance. Il joue le rôle d'OPAL : il accuse réception de chaque message et l'écrit dans un CSV. Sur le PC :

```sh
python recepteur_test.py --port 1884 --csv recu.csv
ssh -N -R 18830:127.0.0.1:1884 opal@<ip du Pi>      # le Pi joint le PC par localhost:18830
```

## Tests

`python test_relais_opal.py` (sous Windows, avec `PYTHONIOENCODING=utf-8`) : 12 tests, sans réseau. Ils couvrent le format G2, les transitions d'état, la file, l'absence de doublon pour une alerte retenue, la reprise après un redémarrage, l'envoi dans l'ordre au retour de la connexion et l'attente de l'accusé sans republier.

Essai réel avec une coupure d'Internet : `passerelle/resilience/essai_R2_coupure_internet/rattrapage/`.
