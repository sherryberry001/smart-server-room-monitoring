"""Koppling mellan MQTT-brokern och MonitorService.

Ämnesstruktur (topic root är ssrms/v1 som standard):
  ssrms/v1/<nod-id>/telemetry      nod -> server, JSON med mätvärden
  ssrms/v1/<nod-id>/status         nod -> server, "online" eller "offline"
                                    (offline skickas av brokern som Last Will)
  ssrms/v1/config/thresholds       server -> noder, gränsvärden (retained)

paho-mqtt sköter återanslutningen själv. Efter varje ny anslutning
prenumererar bryggan igen och publicerar gränsvärdena.
"""

from __future__ import annotations

import json
import logging
from typing import Any

import paho.mqtt.client as mqtt

from .config import Settings
from .service import MonitorService

log = logging.getLogger(__name__)


class MqttBridge:
    def __init__(self, settings: Settings, service: MonitorService) -> None:
        self.settings = settings
        self.service = service
        self.root = settings.topic_root
        self._root_parts = self.root.split("/")
        self.client = mqtt.Client(
            mqtt.CallbackAPIVersion.VERSION2,
            client_id=settings.mqtt_client_id,
            protocol=mqtt.MQTTv311,
        )
        if settings.mqtt_username:
            self.client.username_pw_set(settings.mqtt_username, settings.mqtt_password)
        if settings.mqtt_tls:
            self.client.tls_set(ca_certs=settings.mqtt_ca_file)
        self.client.reconnect_delay_set(min_delay=1, max_delay=30)
        self.client.on_connect = self._on_connect
        self.client.on_disconnect = self._on_disconnect
        self.client.on_message = self._on_message
        service.publisher = self

    def start(self) -> None:
        log.info("Ansluter till MQTT %s:%s", self.settings.mqtt_host, self.settings.mqtt_port)
        self.client.connect_async(self.settings.mqtt_host, self.settings.mqtt_port, keepalive=30)
        self.client.loop_start()

    def stop(self) -> None:
        self.client.disconnect()
        self.client.loop_stop()

    def _on_connect(self, client: mqtt.Client, userdata: Any, flags: Any, reason_code: Any, properties: Any) -> None:
        if reason_code.is_failure:
            log.error("MQTT-anslutningen nekades: %s", reason_code)
            return
        log.info("Ansluten till MQTT-brokern")
        client.subscribe([(f"{self.root}/+/telemetry", 1), (f"{self.root}/+/status", 1)])
        self.publish_thresholds(self.service.thresholds.to_dict())
        self.service.set_mqtt_connected(True)

    def _on_disconnect(self, client: mqtt.Client, userdata: Any, flags: Any, reason_code: Any, properties: Any) -> None:
        log.warning("Tappade anslutningen till MQTT-brokern (%s), försöker igen", reason_code)
        self.service.set_mqtt_connected(False)

    def _on_message(self, client: mqtt.Client, userdata: Any, msg: mqtt.MQTTMessage) -> None:
        try:
            self.dispatch(msg.topic, msg.payload)
        except Exception:  # noqa: BLE001 - ett trasigt meddelande får inte stoppa MQTT-tråden
            log.exception("Fel vid hantering av meddelande på %s", msg.topic)

    def dispatch(self, topic: str, payload: bytes) -> None:
        parts = topic.split("/")
        if len(parts) != len(self._root_parts) + 2 or parts[: len(self._root_parts)] != self._root_parts:
            return
        node_id, kind = parts[-2], parts[-1]
        if kind == "telemetry":
            self.service.handle_telemetry(node_id, payload)
        elif kind == "status":
            self.service.handle_status(node_id, payload)

    def publish_thresholds(self, data: dict[str, Any]) -> None:
        self.client.publish(f"{self.root}/config/thresholds", json.dumps(data), qos=1, retain=True)
