#!/usr/bin/env bash
# Sauvegarde SQLite, PostgreSQL et configurations ; garde les sept dernières.
set -euo pipefail
source "$(dirname "${BASH_SOURCE[0]}")/commun.sh"
[[ $# == 0 ]] || erreur 'Usage : sauvegarder.sh (réglages dans sauvegarde.env)'
besoin flock
verifier_sqlite "$SQLITE_DB"
if [[ "$REQUIRE_MOUNT" == 1 ]]; then
    besoin mountpoint
    [[ -n "$MOUNT_POINT" ]] && mountpoint -q "$MOUNT_POINT" || erreur 'Le support de sauvegarde est absent.'
    python3 - "$BACKUP_DIR" "$MOUNT_POINT" <<'PY'
import pathlib,sys
backup,usb=map(lambda x:pathlib.Path(x).resolve(),sys.argv[1:])
if not backup.is_relative_to(usb):
    raise SystemExit('BACKUP_DIR doit être situé sur MOUNT_POINT.')
PY
fi
[[ "$BACKUP_DIR" != / ]] || erreur 'BACKUP_DIR ne peut pas être /.'
mkdir -p "$BACKUP_DIR"
chmod 700 "$BACKUP_DIR"
exec 9>"$BACKUP_DIR/.sauvegarde.lock"
flock -n 9 || erreur 'Une sauvegarde est déjà en cours.'
verifier_pg

travail=$(mktemp -d "$BACKUP_DIR/.en-cours.XXXXXX")
trap 'rm -rf -- "$travail"' EXIT
journal 'Sauvegarde des mesures'
sqlite_action backup "$SQLITE_DB" "$travail/mesures.sqlite3"
verifier_sqlite "$travail/mesures.sqlite3"

case "$PG_MODE" in
    docker)
        journal 'Export PostgreSQL depuis le conteneur'
        compose exec -T "$PG_SERVICE" pg_dump -U "$PG_USER" -d "$PG_DB" -Fc > "$travail/chirpstack.dump"
        compose exec -T "$PG_SERVICE" pg_restore --list < "$travail/chirpstack.dump" >/dev/null ;;
    local)
        journal 'Export PostgreSQL local'
        pg_dump -U "$PG_USER" -d "$PG_DB" -Fc > "$travail/chirpstack.dump"
        pg_restore --list "$travail/chirpstack.dump" >/dev/null ;;
    none) journal 'Mode PC partiel : PostgreSQL non sauvegardé' ;;
esac
copier_configs "$travail/config"
printf 'date_utc=%s\npostgresql=%s\n' "$(date -u +%FT%TZ)" "$PG_MODE" > "$travail/informations.txt"
git -C "$PROJECT_DIR" rev-parse HEAD >> "$travail/informations.txt" 2>/dev/null || true
(cd "$travail" && find . -type f ! -name MANIFEST.sha256 -print0 \
    | LC_ALL=C sort -z | xargs -0 sha256sum > MANIFEST.sha256)
touch "$travail/TERMINE"
destination="$BACKUP_DIR/sauvegarde_$(date -u +%Y%m%dT%H%M%S_%NZ)"
mv -- "$travail" "$destination"
trap - EXIT

# Ne supprimer que les sauvegardes produites et terminées par ce script.
mapfile -t anciennes < <(find "$BACKUP_DIR" -mindepth 1 -maxdepth 1 -type d \
    -name 'sauvegarde_*' -printf '%f\n' | LC_ALL=C sort -r)
for ((i=KEEP; i<${#anciennes[@]}; i++)); do
    ancienne="$BACKUP_DIR/${anciennes[i]}"
    [[ ! -f "$ancienne/TERMINE" ]] || rm -rf -- "$ancienne"
done
journal "Sauvegarde terminée : $destination"
