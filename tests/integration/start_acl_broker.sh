#!/usr/bin/env bash
# Startar Mosquitto i Docker med repots riktiga konfiguration
# (deployment/mosquitto/ssrms.conf och acl) och testkonton.
# Används av tests/integration/test_broker_acl.py, lokalt och i CI.
#
#   tests/integration/start_acl_broker.sh [port]
#   SSRMS_TEST_ACL_HOST=localhost SSRMS_TEST_ACL_PORT=18831 pytest -m integration
#
# Lösenorden nedan är testvärden som bara finns i den tillfälliga brokern.

set -euo pipefail

PORT="${1:-18831}"
REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
WORK="$(mktemp -d)"
NAME=ssrms-acl-test

# Mosquitto körs som en egen användare i behållaren och måste kunna läsa
# katalogen och filerna. På Linux ägs passwd av root eftersom den skapas i
# behållaren, så rättigheterna sätts där.
chmod 755 "$WORK"
cp "$REPO/deployment/mosquitto/acl" "$WORK/acl"
chmod 644 "$WORK/acl"
docker run --rm -v "$WORK":/x eclipse-mosquitto:2 sh -c '
  mosquitto_passwd -b -c /x/passwd ssrms-backend test-backend-pw &&
  mosquitto_passwd -b /x/passwd rack-01 test-rack01-pw &&
  mosquitto_passwd -b /x/passwd rack-02 test-rack02-pw &&
  chmod 644 /x/passwd'

docker rm -f "$NAME" >/dev/null 2>&1 || true
docker run -d --rm --name "$NAME" -p "$PORT:1883" \
  -v "$REPO/deployment/mosquitto/ssrms.conf:/mosquitto/config/mosquitto.conf:ro" \
  -v "$WORK:/etc/mosquitto/ssrms:ro" \
  eclipse-mosquitto:2 >/dev/null
sleep 1
docker logs "$NAME" 2>&1 | tail -3
echo "ACL-broker körs på port $PORT (container $NAME)"
