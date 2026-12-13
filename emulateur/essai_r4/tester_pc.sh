#!/usr/bin/env bash
# R4 sur PC : coupure radio simulée (banc_r3 de Gaetan) puis réception par S2.
# Teste la version de origin/main (faire git fetch avant). Ne modifie pas le dépôt.
set -euo pipefail
cd "$(git -C "$(dirname "$0")" rev-parse --show-toplevel)"
REF=${REF:-origin/main}
T=$(mktemp -d)
git archive "$REF" emulateur trame donnees plateforme | tar -x -C "$T"
make -s -C "$T/emulateur" banc_r3 >/dev/null
passer() {   # scénario, mode, coupure
    echo "== $2, $1, coupure $3"
    "$T/emulateur/banc_r3" "$T/donnees/scenarios/$1.csv" "$2" --r3-coupure "$3" --hex >/dev/null 2>"$T/hex.txt"
    grep '^\[R3' "$T/hex.txt"
    node emulateur/essai_r4/rejouer_s2.js "$T/plateforme/flows/s2_reception.json" "$T/trame/decodeur/codec.js" "$T/hex.txt" || true
}
passer scenario_00_SIMULE fixe 21600:36000
passer scenario_03_Y346400501 s4 21600:41400
