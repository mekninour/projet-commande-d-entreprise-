#!/usr/bin/env bash
# Arrêter Node-RED, le moteur et ChirpStack avant une restauration complète.
set -euo pipefail
source "$(dirname "${BASH_SOURCE[0]}")/commun.sh"
[[ $# -ge 2 && $# -le 3 ]] || erreur 'Usage : restaurer.sh DOSSIER --confirmer [--config-seule]'
sauvegarde=$(realpath "$1")
[[ "$2" == --confirmer ]] || erreur 'Ajouter --confirmer après le dossier choisi.'
config_seule=0
if [[ $# == 3 ]]; then
    [[ "$3" == --config-seule ]] || erreur 'Option inconnue.'
    config_seule=1
fi
[[ -f "$sauvegarde/TERMINE" && -f "$sauvegarde/MANIFEST.sha256" ]] || erreur 'Sauvegarde absente ou incomplète.'
(cd "$sauvegarde" && sha256sum --check --status MANIFEST.sha256) || erreur 'Sauvegarde modifiée ou endommagée.'
verifier_sqlite "$sauvegarde/mesures.sqlite3"

if [[ "$config_seule" == 1 ]]; then
    restaurer_configs "$sauvegarde/config"
    journal 'Configurations restaurées ; démarrer PostgreSQL avant la restauration complète.'
    exit 0
fi

if [[ -f "$sauvegarde/chirpstack.dump" ]]; then
    [[ "$PG_MODE" != none ]] || erreur 'Cette sauvegarde contient PostgreSQL : choisir PG_MODE=docker ou local.'
    verifier_pg
    if [[ "$PG_MODE" == docker ]]; then
        compose exec -T "$PG_SERVICE" pg_restore --list < "$sauvegarde/chirpstack.dump" >/dev/null
    else
        pg_restore --list "$sauvegarde/chirpstack.dump" >/dev/null
    fi
else
    [[ "$PG_MODE" == none ]] || erreur 'Sauvegarde PC partielle : elle ne contient pas PostgreSQL.'
fi

# Conserver les mesures actuelles à côté de la base, avant tout remplacement.
mkdir -p "$(dirname "$SQLITE_DB")"
if [[ -f "$SQLITE_DB" ]]; then
    verifier_sqlite "$SQLITE_DB"
    avant="$SQLITE_DB.avant-restauration-$(date -u +%Y%m%dT%H%M%S_%NZ)"
    sqlite_action backup "$SQLITE_DB" "$avant"
    journal "Ancienne base conservée : $avant"
fi
if [[ -f "$sauvegarde/chirpstack.dump" ]]; then
    journal 'Restauration PostgreSQL'
    if [[ "$PG_MODE" == docker ]]; then
        compose exec -T "$PG_SERVICE" pg_restore -U "$PG_USER" -d "$PG_DB" \
            --clean --if-exists --no-owner --no-acl --exit-on-error --single-transaction \
            < "$sauvegarde/chirpstack.dump"
    else
        pg_restore -U "$PG_USER" -d "$PG_DB" --clean --if-exists --no-owner --no-acl \
            --exit-on-error --single-transaction "$sauvegarde/chirpstack.dump"
    fi
fi
sqlite_action restore "$SQLITE_DB" "$sauvegarde/mesures.sqlite3"
verifier_sqlite "$SQLITE_DB"
chmod 600 "$SQLITE_DB"
restaurer_configs "$sauvegarde/config"
journal 'Restauration terminée. Relancer les services et vérifier les mesures.'
