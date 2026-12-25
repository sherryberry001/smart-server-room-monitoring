#!/usr/bin/env bash
# Säkerhetskopierar databasen med SQLite:s backup-funktion, som fungerar
# medan servern kör. Sparar 14 dagar bakåt. Installeras som /usr/local/bin/ssrms-backup.
#
#   sudo ssrms-backup                 # till /var/backups/ssrms
#   sudo ssrms-backup /mnt/usb/ssrms  # till valfri katalog
#
# Exempel på schemaläggning (crontab -e som root), varje natt 03:15:
#   15 3 * * * /usr/local/bin/ssrms-backup

set -euo pipefail

DB="${SSRMS_DB_PATH:-/var/lib/ssrms/ssrms.db}"
DEST="${1:-/var/backups/ssrms}"
STAMP="$(date +%Y%m%d-%H%M%S)"

install -d -m 750 "$DEST"
python3 - "$DB" "$DEST/ssrms-$STAMP.db" <<'PY'
import sqlite3
import sys

source = sqlite3.connect(f"file:{sys.argv[1]}?mode=ro", uri=True)
target = sqlite3.connect(sys.argv[2])
with target:
    source.backup(target)
print(f"Säkerhetskopia sparad: {sys.argv[2]}")
PY
find "$DEST" -name 'ssrms-*.db' -mtime +14 -delete
