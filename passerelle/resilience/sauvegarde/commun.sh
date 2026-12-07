#!/usr/bin/env bash
# Fonctions communes aux deux scripts. Fichiers locaux, jamais de secret affiché.
set -euo pipefail
umask 077

erreur() { printf 'ERREUR : %s\n' "$*" >&2; exit 1; }
besoin() { command -v "$1" >/dev/null 2>&1 || erreur "Commande manquante : $1"; }
journal() { printf '%s %s\n' "$(date -u +%FT%TZ)" "$*"; }

SCRIPT_DIR=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
PROJECT_DIR=$(cd "$SCRIPT_DIR/../../.." && pwd)
SQLITE_DB="$HOME/.node-red/pce92.db"
NODE_RED_DIR="$HOME/.node-red"
CHIRPSTACK_DIR="$HOME/chirpstack-docker"
FORWARDER_DIR="$HOME/lora-forwarder"
BACKUP_DIR="$HOME/sauvegardes-pce92"
KEEP=7
REQUIRE_MOUNT=0
MOUNT_POINT=""
PG_MODE=docker
PG_SERVICE=postgres
PG_USER=chirpstack
PG_DB=chirpstack
CONFIG_FILE=${PCE92_BACKUP_CONFIG:-$HOME/.config/pce92/sauvegarde.env}
[[ ! -f "$CONFIG_FILE" ]] || source "$CONFIG_FILE"

besoin sqlite3
besoin python3
besoin sha256sum
[[ "$KEEP" =~ ^[1-9][0-9]*$ ]] || erreur 'KEEP doit être un entier positif.'
case "$PG_MODE" in docker|local|none) ;; *) erreur 'PG_MODE doit valoir docker, local ou none.' ;; esac

compose() { (cd "$CHIRPSTACK_DIR" && docker compose "$@"); }
verifier_pg() {
    case "$PG_MODE" in
        docker) besoin docker; compose exec -T "$PG_SERVICE" pg_isready -U "$PG_USER" -d "$PG_DB" >/dev/null ;;
        local) besoin pg_dump; besoin pg_restore; besoin pg_isready
               pg_isready -U "$PG_USER" -d "$PG_DB" >/dev/null ;;
        none) ;; # mode PC explicite ; une sauvegarde partielle sera signalée
    esac
}
sqlite_action() {
    # La commande .backup/.restore utilise l'API SQLite, y compris en mode WAL.
    local commande=$1 base=$2 fichier=$3 argument
    argument=$(python3 -c 'import json,sys; print(json.dumps(sys.argv[1],ensure_ascii=False))' "$fichier")
    sqlite3 -batch -bail -cmd '.timeout 15000' "$base" ".$commande $argument"
}
verifier_sqlite() {
    [[ -f "$1" ]] || erreur "Base absente : $1"
    [[ "$(sqlite3 -batch -bail "$1" 'PRAGMA quick_check;')" == ok ]] || erreur "Base SQLite invalide : $1"
}
copier_fichier() {
    local source=$1 destination=$2
    if [[ -f "$source" ]]; then
        mkdir -p "$(dirname "$destination")"
        cp -p -- "$source" "$destination"
        chmod 600 "$destination"
    fi
}
copier_configs() {
    local destination=$1 fichier
    mkdir -p "$destination"/{chirpstack,forwarder,node-red,projet}
    if [[ -d "$CHIRPSTACK_DIR/configuration" ]]; then
        cp -a -- "$CHIRPSTACK_DIR/configuration" "$destination/chirpstack/"
    elif [[ "$PG_MODE" != none ]]; then
        erreur "Configuration ChirpStack absente : $CHIRPSTACK_DIR/configuration"
    fi
    for fichier in docker-compose.yml docker-compose.yaml compose.yml compose.yaml .env; do
        copier_fichier "$CHIRPSTACK_DIR/$fichier" "$destination/chirpstack/$fichier"
        copier_fichier "$FORWARDER_DIR/$fichier" "$destination/forwarder/$fichier"
    done
    [[ ! -d "$FORWARDER_DIR/config" ]] || cp -a -- "$FORWARDER_DIR/config" "$destination/forwarder/"
    for fichier in "$NODE_RED_DIR"/flows*.json "$NODE_RED_DIR"/settings.js \
        "$NODE_RED_DIR"/package.json "$NODE_RED_DIR"/package-lock.json "$NODE_RED_DIR"/.config.runtime.json; do
        copier_fichier "$fichier" "$destination/node-red/$(basename "$fichier")"
    done
    for fichier in seuils.csv parametres_alerte.json; do
        copier_fichier "$PROJECT_DIR/plateforme/config/$fichier" "$destination/projet/$fichier"
    done
    # Le parent privé protège les secrets ; conserver les droits des TOML
    # afin que les conteneurs puissent les relire après restauration.
    chmod 700 "$destination"
}
restaurer_configs() {
    local source=$1 dossier cible fichier
    for dossier in chirpstack forwarder node-red projet; do
        case "$dossier" in
            chirpstack) cible=$CHIRPSTACK_DIR ;;
            forwarder) cible=$FORWARDER_DIR ;;
            node-red) cible=$NODE_RED_DIR ;;
            projet) cible=$PROJECT_DIR/plateforme/config ;;
        esac
        if [[ -d "$source/$dossier" ]]; then
            mkdir -p "$cible"
            cp -a -- "$source/$dossier/." "$cible/"
        fi
    done
    # Ces fichiers sont privés même si le support USB ne conserve pas les droits.
    for fichier in "$CHIRPSTACK_DIR/.env" "$NODE_RED_DIR/flows_cred.json" "$NODE_RED_DIR/.config.runtime.json"; do
        [[ ! -f "$fichier" ]] || chmod 600 "$fichier"
    done
}
