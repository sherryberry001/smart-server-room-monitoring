"""Inställningar för noden som inte är hemliga.

Hemligheter (Wi-Fi-lösenord, MQTT-lösenord) ligger i node_secrets.py som
aldrig checkas in. Stiften gäller kopplingen i docs/08-kopplingsschema.md.
"""

TOPIC_ROOT = "ssrms/v1"
READ_INTERVAL_S = 10

# Sensor: "DHT22" (rekommenderas) eller "DHT11"
SENSOR_TYPE = "DHT22"
SENSOR_PIN = 15  # GP15, fysiskt stift 20
SENSOR_FAILURES_BEFORE_ERROR = 3

# RGB-LED: (röd, grön, blå) = GP16 (stift 21), GP17 (stift 22), GP18 (stift 24)
LED_PINS = (16, 17, 18)
LED_COMMON_ANODE = False
LED_BRIGHTNESS = 0.3

MQTT_KEEPALIVE_S = 30
MQTT_TLS = False
MQTT_CA_FILE = None  # till exempel "ca.crt" uppladdad till Picon, se driftsättningsguiden

WIFI_COUNTRY = "SE"
WIFI_CONNECT_TIMEOUT_S = 20

# Hårdvaruvakthund som startar om Picon om loopen hänger sig. Aktivera
# först när noden har testats på hårdvaran, se ADR-013.
WATCHDOG = False
