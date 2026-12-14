#!/bin/sh
# PCE 92 – Chaîne complète sur un PC, sans radio ni Raspberry Pi (Linux ou macOS).
#   injecteur S5 -> Mosquitto -> Node-RED (flux du Pi tout-opal.json : S2, S3, tableaux de bord)
#   -> moteur d'alerte -> relais OPAL -> faux serveur OPAL (recepteur_test.py)
# puis vérification automatique (verifier_chaine_pc.py) et coupure du serveur OPAL (rattrapage).
#
# Prérequis : mosquitto (+ mosquitto_sub), Node.js 18+, Python 3 avec paho-mqtt < 2, sqlite3.
#   Node-RED et ses modules sont installés dans le dossier de travail au premier lancement (npm).
# Usage, depuis la racine du dépôt :  sh tests/sans_materiel/chaine_pc/lancer_chaine_pc.sh [dossier_de_travail]
# Ports utilisés : 1883 (Mosquitto local), 1885 (faux OPAL), 1880 (Node-RED). Durée : environ 3 min.
set -e
RACINE=$(cd "$(dirname "$0")/../../.." && pwd)
W=${1:-/tmp/pce92_chaine_pc}
PY=${PYTHON:-python3}
ICI="$RACINE/tests/sans_materiel/chaine_pc"
rm -rf "$W"; mkdir -p "$W/nr" "$W/moteur/plateforme/config"
PIDS=""
arreter() { for p in $PIDS; do kill "$p" 2>/dev/null || true; done; }
trap arreter EXIT

# 1. Node-RED avec le flux du Pi ; la base SQLite va dans le dossier de travail
( cd "$W/nr" && npm init -y >/dev/null && npm install --silent node-red@4 node-red-node-sqlite @flowfuse/node-red-dashboard >/dev/null )
$PY - "$RACINE" "$W" <<'PYEOF'
import json, sys
racine, w = sys.argv[1], sys.argv[2]
d = json.load(open(f"{racine}/plateforme/pi-nodered/flows/tout-opal.json", encoding="utf-8"))
for n in d:
    if n["type"] == "sqlitedb":
        n["db"] = f"{w}/nr/pce92.db"
json.dump(d, open(f"{w}/nr/flows.json", "w", encoding="utf-8"))
PYEOF
cat > "$W/nr/settings.js" <<JSEOF
module.exports = { flowFile: 'flows.json', uiPort: 1880, credentialSecret: false,
  functionGlobalContext: { codec: require('$RACINE/trame/decodeur/codec.js') } };
JSEOF
cp "$RACINE/plateforme/pi-nodered/moteur/moteur_alerte.py" "$W/moteur/"
cp "$RACINE/plateforme/pi-nodered/moteur/plateforme/config/"* "$W/moteur/plateforme/config/"
# Capteurs fictifs 1 à 9 de l'injecteur (seuil 300 mm) : seuils propres au test, pas ceux du Pi.
cp "$RACINE/tests/sans_materiel/chaine_pc/seuils_test.csv" "$W/moteur/plateforme/config/seuils.csv"

mosquitto -p 1883 > "$W/mosquitto.log" 2>&1 & PIDS="$PIDS $!"
sleep 1
( cd "$W/nr" && exec ./node_modules/.bin/node-red -u "$W/nr" ) > "$W/nodered.log" 2>&1 & PIDS="$PIDS $!"
mosquitto_sub -p 1883 -v -t 'pce92/#' > "$W/bus.log" 2>&1 & PIDS="$PIDS $!"
( cd "$W/moteur" && exec $PY -u moteur_alerte.py ) > "$W/moteur.log" 2>&1 & PIDS="$PIDS $!"
( cd "$RACINE/plateforme/pi-nodered/relais_opal" && exec $PY -u recepteur_test.py --port 1885 --csv "$W/opal_recu.csv" ) > "$W/opal.log" 2>&1 & OPAL=$!
( cd "$RACINE/plateforme/pi-nodered/relais_opal" && OPAL_PORT=1885 FILE_ATTENTE="$W/export_opal.db" exec $PY -u relais_opal.py ) > "$W/relais.log" 2>&1 & PIDS="$PIDS $!"
sleep 15
grep -q "Started flows" "$W/nodered.log" || { echo "Node-RED n'a pas démarré : voir $W/nodered.log"; exit 1; }

# 2. Les scénarios de l'injecteur (un nœud par scénario, comme test_AL7.py)
cd "$RACINE/plateforme/injecteur"
i=0
for s in normal montee montee_rapide pic trame_perdue doublon capteur_muet mesure_invalide; do
  i=$((i+1)); $PY injecteur.py --scenario "$s" --node-id $i --vitesse 900 > "$W/injecteur_$s.log" 2>&1
done
$PY injecteur.py --scenario retransmission_differee --node-id 9 --vitesse 900 --format chirpstack > "$W/injecteur_retransmission.log" 2>&1
sleep 5
echo "== Vérification de la chaîne"
$PY "$ICI/verifier_chaine_pc.py" "$W/bus.log" "$W/opal_recu.csv" "$W/nr/pce92.db" || ECHEC=1

# 3. Coupure du serveur OPAL : les alertes attendent dans la file, puis sont renvoyées
echo "== Coupure du serveur OPAL pendant une alerte"
kill $OPAL; sleep 1
AVANT=$(($(wc -l < "$W/opal_recu.csv") - 1))
$PY injecteur.py --scenario montee_rapide --node-id 3 --vitesse 900 > "$W/injecteur_coupure.log" 2>&1
sleep 3
ATTENTE=$(grep -c "^\[FILE\]" "$W/relais.log" || true)
( cd "$RACINE/plateforme/pi-nodered/relais_opal" && exec $PY -u recepteur_test.py --port 1885 --csv "$W/opal_recu.csv" ) >> "$W/opal.log" 2>&1 & PIDS="$PIDS $!"
sleep 30
APRES=$(($(wc -l < "$W/opal_recu.csv") - 1))
if [ $((APRES - AVANT)) -gt 0 ] && tail -n1 "$W/relais.log" | grep -q "(0 en attente)"; then
  echo "  OK     C15 coupure OPAL : $((APRES - AVANT)) alerte(s) gardée(s) puis renvoyée(s), file vide"
else
  echo "  ÉCHEC  C15 coupure OPAL : $((APRES - AVANT)) alerte(s) renvoyée(s) ; voir $W/relais.log"; ECHEC=1
fi
echo "Journaux : $W"
exit ${ECHEC:-0}
