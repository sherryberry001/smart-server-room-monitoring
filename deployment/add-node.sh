#!/usr/bin/env bash
# Skapar ett MQTT-konto för en ny sensornod. Användarnamnet är nod-id:t,
# vilket brokerns ACL använder för att låsa noden till sina egna ämnen.
# Installeras som /usr/local/bin/ssrms-add-node.
#
#   sudo ssrms-add-node rack-01

set -euo pipefail

NODE_ID="${1:-}"
PASSWD_FILE=/etc/mosquitto/ssrms/passwd

if [[ $EUID -ne 0 ]]; then
  echo "Kör med sudo." >&2
  exit 1
fi
if [[ ! "$NODE_ID" =~ ^[a-z0-9][a-z0-9-]{1,31}$ || "$NODE_ID" == "config" || "$NODE_ID" == "ssrms-backend" ]]; then
  echo "Ogiltigt nod-id. Använd små bokstäver, siffror och bindestreck, till exempel rack-01." >&2
  exit 1
fi

PASS="$(python3 -c 'import secrets; print(secrets.token_urlsafe(18))')"
mosquitto_passwd -b "$PASSWD_FILE" "$NODE_ID" "$PASS"
systemctl reload mosquitto 2>/dev/null || systemctl restart mosquitto

cat <<EOF
MQTT-konto skapat för $NODE_ID. Fyll i firmware/node_secrets.py:

  NODE_ID = "$NODE_ID"
  MQTT_USER = "$NODE_ID"
  MQTT_PASSWORD = "$PASS"

Lösenordet visas bara nu. Kör skriptet igen för att byta lösenord.
EOF
