"""Startpunkt på Picon. MicroPython kör main.py automatiskt vid uppstart.

Här kopplas den riktiga hårdvaran ihop med NodeApp. All logik finns i
lib/ssrms_node/.
"""

import sys
import time

import config
import machine

try:
    import node_secrets
except ImportError:
    print("node_secrets.py saknas. Kopiera node_secrets.example.py, fyll i och ladda upp.")
    raise

from ssrms_node.app import NodeApp
from ssrms_node.hw import ClimateSensor, MicroClock, RgbLed, Wifi, rand_below
from umqtt.simple import MQTTClient


def make_ssl_context():
    if not config.MQTT_TLS:
        return None
    import ssl

    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    if config.MQTT_CA_FILE:
        ctx.load_verify_locations(cafile=config.MQTT_CA_FILE)
        ctx.verify_mode = ssl.CERT_REQUIRED
    return ctx


def make_mqtt_factory():
    ssl_ctx = make_ssl_context()
    port = getattr(node_secrets, "MQTT_PORT", 8883 if config.MQTT_TLS else 1883)

    def factory(client_id):
        kwargs = {
            "port": port,
            "user": node_secrets.MQTT_USER,
            "password": node_secrets.MQTT_PASSWORD,
            "keepalive": config.MQTT_KEEPALIVE_S,
        }
        if ssl_ctx is not None:
            kwargs["ssl"] = ssl_ctx
        return MQTTClient(client_id, node_secrets.MQTT_HOST, **kwargs)

    return factory


def main():
    led = RgbLed(config.LED_PINS, config.LED_COMMON_ANODE, config.LED_BRIGHTNESS)
    led.set((0, 0, 255))
    app = NodeApp(
        cfg=config,
        node_id=node_secrets.NODE_ID,
        led=led,
        sensor=ClimateSensor(config.SENSOR_PIN, config.SENSOR_TYPE),
        wifi=Wifi(
            node_secrets.WIFI_SSID,
            node_secrets.WIFI_PASSWORD,
            hostname=node_secrets.NODE_ID,
            country=config.WIFI_COUNTRY,
        ),
        mqtt_factory=make_mqtt_factory(),
        clock=MicroClock(),
        rand=rand_below,
        heartbeat_led=machine.Pin("LED", machine.Pin.OUT),
        watchdog=machine.WDT(timeout=8000) if config.WATCHDOG else None,
    )
    app.run(time.sleep_ms)


try:
    main()
except KeyboardInterrupt:
    print("Avbrutet från REPL")
except Exception as exc:
    # Oväntat fel: skriv ut det och starta om efter en stund i stället för
    # att bli stående. Omstarten syns som en ny sekvens i dashboarden.
    sys.print_exception(exc)
    time.sleep(10)
    machine.reset()
