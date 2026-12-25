#!/usr/bin/env bash
# Kör backendens administrationsverktyg som tjänsteanvändaren ssrms,
# med samma konfiguration som tjänsten. Installeras som /usr/local/bin/ssrms-cli.
#
#   sudo ssrms-cli create-user anna --role admin
#   sudo ssrms-cli list-users
#   sudo ssrms-cli delete-user anna

set -euo pipefail

if [[ $EUID -ne 0 ]]; then
  echo "Kör med sudo." >&2
  exit 1
fi

cd /opt/ssrms/backend
set -a
# shellcheck disable=SC1091
. /etc/ssrms/ssrms.env
set +a
# Körs som ssrms så att databasfilen behåller rätt ägare.
exec sudo -E -u ssrms /opt/ssrms/.venv/bin/python -m ssrms.cli "$@"
