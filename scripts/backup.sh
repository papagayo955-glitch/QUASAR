#!/bin/sh
# Writes an encrypted copy of the database to backups/. Needs BACKUP_PASSPHRASE in the environment.
set -eu
cd "$(dirname "$0")/.."
: "${BACKUP_PASSPHRASE:?Set BACKUP_PASSPHRASE. Without it the backup cannot be restored.}"
export BACKUP_PASSPHRASE
umask 077
mkdir -p backups
out="backups/quasar-$(date +%Y%m%d-%H%M%S).dump.enc"
tmp="$(mktemp)"
trap 'rm -f "$tmp"' EXIT
docker compose exec -T db pg_dump -U fi -Fc fi > "$tmp"
openssl enc -aes-256-cbc -pbkdf2 -iter 600000 -salt -pass env:BACKUP_PASSPHRASE -in "$tmp" -out "$out"
echo "$out"
