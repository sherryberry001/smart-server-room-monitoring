"""Integrationstest mot en riktig Mosquitto-broker (FR-02, FR-07, FR-10, FR-11, FR-14).

Körs bara när SSRMS_TEST_MQTT_HOST är satt, till exempel:

  docker run -d --rm -p 18830:1883 eclipse-mosquitto:2 mosquitto -c /mosquitto-no-auth.conf
  SSRMS_TEST_MQTT_HOST=localhost SSRMS_TEST_MQTT_PORT=18830 pytest -m integration

Varje test använder en egen topic root så att kvarhängande (retained)
meddelanden från tidigare körningar inte påverkar resultatet.
"""

from __future__ import annotations

import json
import os
import time
import uuid
from argparse import Namespace
from pathlib import Path

import paho.mqtt.client as mqtt
import pytest
from ssrms.config import Settings
from ssrms.mqtt_bridge import MqttBridge
from ssrms.service import MonitorService
from ssrms.storage import Storage

HOST = os.environ.get("SSRMS_TEST_MQTT_HOST")
PORT = int(os.environ.get("SSRMS_TEST_MQTT_PORT", "1883"))

pytestmark = [
    pytest.mark.integration,
    pytest.mark.skipif(not HOST, reason="SSRMS_TEST_MQTT_HOST är inte satt"),
]


def wait_for(condition, timeout=8.0, message="villkoret uppfylldes inte"):
    deadline = time.time() + timeout
    while time.time() < deadline:
        if condition():
            return
        time.sleep(0.05)
    raise AssertionError(message)


@pytest.fixture
def root():
    return f"ssrms-test/{uuid.uuid4().hex[:8]}"


@pytest.fixture
def backend(root):
    settings = Settings(
        db_path=Path(":memory:"),
        mqtt_host=HOST,
        mqtt_port=PORT,
        mqtt_client_id=f"ssrms-backend-{uuid.uuid4().hex[:6]}",
        topic_root=root,
        node_timeout_s=10,
    )
    storage = Storage(":memory:")
    service = MonitorService(settings, storage)
    bridge = MqttBridge(settings, service)
    bridge.start()
    wait_for(lambda: service.mqtt_connected, message="backend anslöt inte till brokern")
    yield service
    bridge.stop()
    storage.close()


def node_client(root, node_id):
    received = []
    client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id=f"{node_id}-{uuid.uuid4().hex[:4]}")
    client.will_set(f"{root}/{node_id}/status", "offline", qos=1, retain=True)
    client.on_message = lambda c, u, msg: received.append((msg.topic, msg.payload))
    client.connect(HOST, PORT, keepalive=10)
    client.loop_start()
    client.subscribe(f"{root}/config/thresholds", qos=1)
    client.publish(f"{root}/{node_id}/status", "online", qos=1, retain=True).wait_for_publish(2)
    return client, received


def clear_retained(root, *node_ids):
    client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)
    client.connect(HOST, PORT)
    client.loop_start()
    for topic in [f"{root}/config/thresholds"] + [f"{root}/{n}/status" for n in node_ids]:
        client.publish(topic, b"", qos=1, retain=True).wait_for_publish(2)
    client.disconnect()
    client.loop_stop()


def telemetry(temp, rh=40.0, seq=1, sim=False):
    return json.dumps({"v": 1, "temp_c": temp, "rh_pct": rh, "seq": seq, "fw": "test", "sim": sim})


def test_telemetri_via_broker_lagras_och_larmar(backend, root):
    client, received = node_client(root, "rack-01")
    try:
        client.publish(f"{root}/rack-01/telemetry", telemetry(22.0), qos=1).wait_for_publish(2)
        wait_for(lambda: backend.storage.count_readings() == 1, message="mätvärdet lagrades inte")
        assert backend.nodes()[0]["state"] == "online"

        client.publish(f"{root}/rack-01/telemetry", telemetry(33.5, seq=2), qos=1).wait_for_publish(2)
        wait_for(lambda: backend.room_status()["status"] == "critical", message="inget kritiskt larm")

        # Noden får gränsvärdena som retained-meddelande när den prenumererar.
        wait_for(
            lambda: any(t.endswith("/config/thresholds") for t, _ in received), message="gränsvärden kom inte fram"
        )
        thresholds = json.loads(received[-1][1])
        assert thresholds["temp_c"]["high_crit"] == 32.0
    finally:
        client.disconnect()
        client.loop_stop()
        clear_retained(root, "rack-01")


def test_ändrade_gränsvärden_skickas_ut_till_noderna(backend, root):
    client, received = node_client(root, "rack-01")
    try:
        data = backend.thresholds.to_dict()
        data["temp_c"]["high_warn"] = 24.0
        backend.set_thresholds(data, "test")
        wait_for(
            lambda: any(json.loads(p)["temp_c"]["high_warn"] == 24.0 for t, p in received if p),
            message="nya gränsvärden publicerades inte",
        )
    finally:
        client.disconnect()
        client.loop_stop()
        clear_retained(root, "rack-01")


def test_last_will_markerar_noden_som_frånkopplad(backend, root):
    backend._started_at -= 60  # förbi uppstartens väntetid för offline-larm
    client, _ = node_client(root, "rack-02")
    try:
        client.publish(f"{root}/rack-02/telemetry", telemetry(22.0), qos=1).wait_for_publish(2)
        wait_for(lambda: backend.registry.state_of("rack-02").value == "online")
        # Stäng anslutningen utan DISCONNECT, som vid strömavbrott.
        client.loop_stop()
        client.socket().close()
        wait_for(lambda: backend.registry.state_of("rack-02").value == "offline", message="Last Will kom inte fram")
        assert [a["metric"] for a in backend.active_alarms()] == ["offline"]
    finally:
        clear_retained(root, "rack-02")


def test_simulatorn_via_broker_märks_som_simulerad(backend, root):
    from simulate import SimNode

    args = Namespace(topic_root=root, host=HOST, port=PORT, password=None, username=None, tls=False, ca_file=None)
    node = SimNode("sim-01", "kylfel", args)
    import random

    try:
        node.tick(random.Random(1))
        wait_for(lambda: backend.registry.get("sim-01") is not None and backend.storage.count_readings() >= 1)
        info = backend.nodes()[0]
        assert info["simulated"] is True
        assert backend.room_status()["simulated"] is True
    finally:
        node.stop()
        clear_retained(root, "sim-01")


def test_två_simulatorer_med_samma_nod_id_stör_inte_varandra(root):
    """Regressionstest för avvikelse A-02 i testprotokollet.

    Med samma klient-id kopplar brokern bort den första klienten när den
    andra ansluter, och den första nodens Last Will publiceras.
    """
    from simulate import SimNode

    def args(topic_root):
        return Namespace(
            topic_root=topic_root, host=HOST, port=PORT, password=None, username=None, tls=False, ca_file=None
        )

    statuses = []
    watcher = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)
    watcher.on_message = lambda c, u, msg: statuses.append(msg.payload)
    watcher.connect(HOST, PORT)
    watcher.loop_start()
    watcher.subscribe(f"{root}/sim-01/status", qos=1)
    first = SimNode("sim-01", "normal", args(root))
    second = SimNode("sim-01", "normal", args(f"{root}-b"))
    try:
        time.sleep(0.3)
        first.connect()
        wait_for(lambda: b"online" in statuses, message="första simulatorn anslöt inte")
        second.connect()
        time.sleep(1.5)
        assert b"offline" not in statuses, "den första simulatorn kopplades bort av den andra"
    finally:
        first.stop()
        second.stop()
        watcher.disconnect()
        watcher.loop_stop()
        clear_retained(root, "sim-01")
        clear_retained(f"{root}-b", "sim-01")
