"""Mall för nodens hemligheter.

Kopiera till node_secrets.py, fyll i och ladda upp till Picon.
node_secrets.py finns i .gitignore och får aldrig checkas in.
"""

NODE_ID = "rack-01"  # små bokstäver, siffror och bindestreck. Samma som MQTT-användaren.

WIFI_SSID = "byt-mig"
WIFI_PASSWORD = "byt-mig"

MQTT_HOST = "192.168.1.50"  # Raspberry Pi Zero 2 W
MQTT_PORT = 1883  # 8883 om MQTT_TLS = True i config.py
MQTT_USER = "rack-01"
MQTT_PASSWORD = "byt-mig"
