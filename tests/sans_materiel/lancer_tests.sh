#!/bin/sh
# PCE 92 – Tous les tests qui ne demandent aucun matériel (ni carte, ni passerelle, ni Pi).
# Usage, depuis la racine du dépôt :
#   sh tests/sans_materiel/lancer_tests.sh            # tests unitaires et de bout en bout logiciels (~1 min)
#   sh tests/sans_materiel/lancer_tests.sh --chaine   # + chaîne complète sur PC (Mosquitto, Node-RED : ~3 min)
# Prérequis : compilateur C/C++ et make, Node.js, Python 3 ; paho-mqtt < 2 pour --chaine ;
# sqlite3, initdb et pg_ctl (PostgreSQL) pour les tests de sauvegarde (sinon : « non lancé »).
# Le résumé est écrit dans tests/sans_materiel/resultats/resume.txt, le détail dans journaux/.
RACINE=$(cd "$(dirname "$0")/../.." && pwd)
cd "$RACINE" || exit 1
PY=${PYTHON:-python3}
OUT="$RACINE/tests/sans_materiel/resultats"
mkdir -p "$OUT/journaux"
: > "$OUT/resume.txt"
ECHECS=0

suite() {   # suite <identifiant> <description> <commande...>
  id=$1; desc=$2; shift 2
  if "$@" > "$OUT/journaux/$id.txt" 2>&1; then r="RÉUSSI"; else r="ÉCHOUÉ"; ECHECS=$((ECHECS + 1)); fi
  bilan=$(grep -E "réussi|Ran [0-9]+ test|Tous les tests|OK \(identique|identique" "$OUT/journaux/$id.txt" | tail -n 1)
  printf '%-7s %-6s %s  [%s]\n' "$r" "$id" "$desc" "$bilan" | tee -a "$OUT/resume.txt"
}
non_lance() { printf '%-7s %-6s %s  [%s]\n' "NON LANCÉ" "$1" "$2" "$3" | tee -a "$OUT/resume.txt"; }

make -s -C emulateur > "$OUT/journaux/compilation.txt" 2>&1 || { echo "Compilation du banc impossible"; exit 1; }

suite TU1 "Encodeur C : trame de référence du contrat"      make -s -C emulateur test
suite TU2 "Décodeur ChirpStack (codec.js)"                   node trame/decodeur/test_codec.js
suite TU3 "Node-RED S2 : contrôle seq, doublons, retards"    node plateforme/flows/test_s2.js
suite TU4 "Injecteur de trames (scénarios S5)"               $PY plateforme/injecteur/test_injecteur.py
suite TU5 "Moteur d'alerte : réglages (AL4)"                 $PY plateforme/config/test_parametres.py
suite TU6 "Moteur d'alerte : capteurs muets"                 $PY plateforme/config/test_capteurs_muets.py
suite TU7 "Relais OPAL : format G2, file d'attente"          $PY plateforme/pi-nodered/relais_opal/test_relais_opal.py
if [ "$(id -u)" = "0" ]; then
  non_lance TU8 "Sauvegarde et restauration de la passerelle" "PostgreSQL refuse de tourner en root : relancer sans sudo"
elif command -v sqlite3 >/dev/null && command -v initdb >/dev/null && command -v pg_ctl >/dev/null; then
  suite TU8 "Sauvegarde et restauration de la passerelle"    $PY passerelle/resilience/sauvegarde/tests/test_sauvegarde.py
else
  non_lance TU8 "Sauvegarde et restauration de la passerelle" "sqlite3, initdb ou pg_ctl absent"
fi
suite TU9 "Modèle d'autonomie : redonne les chiffres du L1"  $PY mesures/consommation/autonomie.py --verifier
suite TU10 "R6 : programme LoPy4, radio simulée"            $PY emulateur/r6_seuil_distance/test_main_r6_simule.py
suite TU11 "R4 : programme LoPy4, radio simulée"            $PY emulateur/essai_r4/lopy4/test_main_r4_simule.py
suite TI1 "Campagne M2 reproduite à l'identique (88 lignes)" $PY mesures/analyse/analyse_gain.py --verifier
suite TI2 "Code LoPy4 = banc PC (88 lignes)"                 $PY tests/sans_materiel/test_parite_lopy4.py
suite TI3 "Aller-retour encodeur -> décodeur, 11 crues"      node tests/sans_materiel/test_trames_banc_decodeur.js
suite TI4 "R3 : tampon du nœud, coupure radio 5 h 30"        $PY tests/sans_materiel/test_r3_coupure_radio.py
suite TI5 "Moteur d'alerte sur les 11 crues, 4 modes"        $PY tests/sans_materiel/test_alertes_11_crues.py --csv "$OUT/alertes_11_crues.csv"
suite TI6 "R3 de bout en bout : tampon du nœud puis S2"      node tests/sans_materiel/test_r4_noeud_s2.js
if [ "$1" = "--chaine" ]; then
  suite TC1 "Chaîne complète sur PC (injecteur -> OPAL)"     sh tests/sans_materiel/chaine_pc/lancer_chaine_pc.sh
fi
echo
echo "$ECHECS suite(s) en échec. Résumé : tests/sans_materiel/resultats/resume.txt"
exit $ECHECS
