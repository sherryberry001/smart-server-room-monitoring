#!/usr/bin/env bash
# Installerar SSRMS på en Raspberry Pi Zero 2 W med Raspberry Pi OS Lite (Bookworm, 64-bit).
#
# Kör från en klon av repot:  sudo ./deployment/install.sh
#
# Skriptet går att köra flera gånger. Befintlig konfiguration och databas
# lämnas orörda, programfilerna uppdateras.

set -euo pipefail

REPO_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
APP_DIR=/opt/ssrms
DATA_DIR=/var/lib/ssrms
CONF_DIR=/etc/ssrms
MQTT_DIR=/etc/mosquitto/ssrms

if [[ $EUID -ne 0 ]]; then
  echo "Kör skriptet med sudo." >&2
  exit 1
fi

random_secret() {
  python3 -c "import secrets; print(secrets.token_urlsafe($1))"
}

echo "1/7 Installerar paket"
apt-get update -qq
apt-get install -y -qq mosquitto mosquitto-clients python3-venv rsync

echo "2/7 Skapar systemanvändaren ssrms"
id ssrms &>/dev/null || useradd --system --home-dir "$DATA_DIR" --shell /usr/sbin/nologin ssrms
install -d -o ssrms -g ssrms -m 750 "$DATA_DIR"

echo "3/7 Kopierar programmet till $APP_DIR"
install -d -m 755 "$APP_DIR"
rsync -a --delete \
  --exclude .git --exclude .venv --exclude '*.db' --exclude '.env' \
  --exclude firmware --exclude tests --exclude docs \
  "$REPO_DIR"/ "$APP_DIR"/
python3 -m venv "$APP_DIR/.venv"
"$APP_DIR/.venv/bin/pip" install -q --upgrade pip
"$APP_DIR/.venv/bin/pip" install -q -r "$APP_DIR/backend/requirements.txt"

echo "4/7 Konfiguration i $CONF_DIR"
install -d -m 750 -o root -g ssrms "$CONF_DIR"
NEW_MQTT_PASS=""
if [[ ! -f "$CONF_DIR/ssrms.env" ]]; then
  NEW_MQTT_PASS="$(random_secret 24)"
  sed -e "s|^SSRMS_MQTT_PASSWORD=.*|SSRMS_MQTT_PASSWORD=$NEW_MQTT_PASS|" \
      -e "s|^SSRMS_SECRET_KEY=.*|SSRMS_SECRET_KEY=$(random_secret 48)|" \
      "$REPO_DIR/deployment/env/ssrms.env.example" > "$CONF_DIR/ssrms.env"
  chown root:ssrms "$CONF_DIR/ssrms.env"
  chmod 640 "$CONF_DIR/ssrms.env"
  echo "   Skapade $CONF_DIR/ssrms.env med slumpade hemligheter"
else
  echo "   $CONF_DIR/ssrms.env finns redan och lämnas orörd"
fi

echo "5/7 Mosquitto med inloggning och behörigheter"
install -d -m 750 -o root -g mosquitto "$MQTT_DIR"
install -m 640 -o root -g mosquitto "$REPO_DIR/deployment/mosquitto/acl" "$MQTT_DIR/acl"
install -m 644 "$REPO_DIR/deployment/mosquitto/ssrms.conf" /etc/mosquitto/conf.d/ssrms.conf
if [[ ! -f "$MQTT_DIR/passwd" ]]; then
  install -m 640 -o root -g mosquitto /dev/null "$MQTT_DIR/passwd"
fi
if [[ -n "$NEW_MQTT_PASS" ]]; then
  mosquitto_passwd -b "$MQTT_DIR/passwd" ssrms-backend "$NEW_MQTT_PASS"
fi
systemctl enable --quiet mosquitto
systemctl restart mosquitto

echo "6/7 systemd-tjänsten ssrms-backend"
install -m 644 "$REPO_DIR/deployment/systemd/ssrms-backend.service" /etc/systemd/system/ssrms-backend.service
install -m 755 "$REPO_DIR/deployment/ssrms-cli.sh" /usr/local/bin/ssrms-cli
install -m 755 "$REPO_DIR/deployment/add-node.sh" /usr/local/bin/ssrms-add-node
install -m 755 "$REPO_DIR/deployment/backup.sh" /usr/local/bin/ssrms-backup
systemctl daemon-reload
systemctl enable --quiet ssrms-backend
systemctl restart ssrms-backend

echo "7/7 Kontroll"
sleep 3
if curl -fsS "http://127.0.0.1:8080/api/health" >/dev/null 2>&1; then
  echo "   Backend svarar på port 8080"
else
  echo "   Backend svarar inte ännu. Se: journalctl -u ssrms-backend -n 50" >&2
fi

cat <<EOF

Klart. Nästa steg:
  1. Skapa en administratör:   sudo ssrms-cli create-user admin --role admin
  2. Skapa MQTT-konto per nod:  sudo ssrms-add-node rack-01
  3. Öppna dashboarden:         http://$(hostname -I | awk '{print $1}'):8080
EOF
