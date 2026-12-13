#!/usr/bin/env bash
# À lancer dans une nouvelle installation ; le fichier .env reste privé.
set -euo pipefail
umask 077
cd "$(dirname "${BASH_SOURCE[0]}")"
if [[ -e .env ]]; then
    printf '%s\n' '.env existe déjà, il est conservé.'
    exit 0
fi
command -v openssl >/dev/null || { printf '%s\n' 'Installer openssl.' >&2; exit 1; }
password=$(openssl rand -hex 24)
secret=$(openssl rand -hex 32)
printf 'POSTGRES_PASSWORD=%s\nCHIRPSTACK_API_SECRET=%s\n' "$password" "$secret" > .env
chmod 600 .env
printf '%s\n' '.env créé avec des valeurs aléatoires. Ne pas le déposer dans Git.'
