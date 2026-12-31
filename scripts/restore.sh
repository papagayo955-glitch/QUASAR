#!/bin/sh
# Replaces the database with a backup. Usage: scripts/restore.sh backups/<file>.dump.enc
set -eu
cd "$(dirname "$0")/.."
: "${1:?Give the backup file.}" "${BACKUP_PASSPHRASE:?Set BACKUP_PASSPHRASE.}"
export BACKUP_PASSPHRASE
umask 077
tmp="$(mktemp)"
trap 'rm -f "$tmp"' EXIT
openssl enc -d -aes-256-cbc -pbkdf2 -iter 600000 -pass env:BACKUP_PASSPHRASE -in "$1" -out "$tmp"
printf 'This replaces everything in the database with %s. Type yes to continue: ' "$1"
read -r answer
[ "$answer" = yes ] || exit 1
docker compose stop api worker
docker compose exec -T db pg_restore -U fi -d fi --clean --if-exists --single-transaction < "$tmp"
docker compose start api worker
