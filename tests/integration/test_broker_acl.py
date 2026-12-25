"""Brokerns säkerhet med repots riktiga konfiguration (NFR-01, US-15).

Kräver en broker startad med tests/integration/start_acl_broker.sh och
SSRMS_TEST_ACL_HOST satt. Testar att:
  - anonyma klienter och fel lösenord nekas
  - en nod bara kan skriva till sina egna ämnen
  - en nod inte kan ändra gränsvärdena eller läsa andra noders data
  - Last Will fungerar med ACL:en
"""

from __future__ import annotations

import os
import time
import uuid

import paho.mqtt.client as mqtt
import pytest

HOST = os.environ.get("SSRMS_TEST_ACL_HOST")
PORT = int(os.environ.get("SSRMS_TEST_ACL_PORT", "18831"))
PASSWORDS = {"ssrms-backend": "test-backend-pw", "rack-01": "test-rack01-pw", "rack-02": "test-rack02-pw"}

pytestmark = [
    pytest.mark.integration,
    pytest.mark.skipif(not HOST, reason="SSRMS_TEST_ACL_HOST är inte satt"),
]


class Client:
    def __init__(self, username: str | None, password: str | None = None, will: tuple[str, str] | None = None):
        self.messages: list[tuple[str, bytes]] = []
        self.connect_result = None
        self.mqtt = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id=f"{username}-{uuid.uuid4().hex[:6]}")
        if username:
            self.mqtt.username_pw_set(username, password if password is not None else PASSWORDS[username])
        if will:
            self.mqtt.will_set(will[0], will[1], qos=1, retain=False)
        self.mqtt.on_connect = lambda c, u, f, rc, p: setattr(self, "connect_result", rc)
        self.mqtt.on_message = lambda c, u, m: self.messages.append((m.topic, m.payload))
        self.mqtt.connect(HOST, PORT, keepalive=10)
        self.mqtt.loop_start()
        deadline = time.time() + 5
        while self.connect_result is None and time.time() < deadline:
            time.sleep(0.02)

    @property
    def accepted(self) -> bool:
        return self.connect_result is not None and not self.connect_result.is_failure

    def subscribe(self, topic: str) -> None:
        self.mqtt.subscribe(topic, qos=1)
        time.sleep(0.2)

    def publish(self, topic: str, payload: str) -> None:
        self.mqtt.publish(topic, payload, qos=1).wait_for_publish(2)

    def close(self) -> None:
        self.mqtt.disconnect()
        self.mqtt.loop_stop()


@pytest.fixture
def backend():
    c = Client("ssrms-backend")
    assert c.accepted
    c.subscribe("ssrms/v1/+/telemetry")
    c.subscribe("ssrms/v1/+/status")
    c.subscribe("ssrms/v1/config/thresholds")
    yield c
    c.close()


def settle():
    time.sleep(0.5)


def test_anonym_klient_nekas():
    c = Client(None)
    assert not c.accepted
    c.close()


def test_fel_lösenord_nekas():
    c = Client("rack-01", "fel-losenord")
    assert not c.accepted
    c.close()


def test_nod_kan_skriva_till_sina_egna_ämnen(backend):
    node = Client("rack-01")
    try:
        node.publish("ssrms/v1/rack-01/telemetry", "egen")
        settle()
        assert ("ssrms/v1/rack-01/telemetry", b"egen") in backend.messages
    finally:
        node.close()


def test_nod_kan_inte_låtsas_vara_en_annan_nod(backend):
    node = Client("rack-01")
    try:
        node.publish("ssrms/v1/rack-02/telemetry", "förfalskad")
        settle()
        assert all(payload != "förfalskad".encode() for _, payload in backend.messages)
    finally:
        node.close()


def test_nod_kan_inte_ändra_gränsvärden(backend):
    node = Client("rack-01")
    try:
        node.publish("ssrms/v1/config/thresholds", "{}")
        settle()
        assert not any(t == "ssrms/v1/config/thresholds" and p == b"{}" for t, p in backend.messages)
    finally:
        node.close()


def test_nod_får_gränsvärden_från_servern(backend):
    node = Client("rack-01")
    try:
        node.subscribe("ssrms/v1/config/thresholds")
        backend.publish("ssrms/v1/config/thresholds", '{"v": 1}')
        settle()
        assert ("ssrms/v1/config/thresholds", b'{"v": 1}') in node.messages
    finally:
        node.close()


def test_nod_kan_inte_läsa_andra_noders_data():
    spy = Client("rack-01")
    other = Client("rack-02")
    try:
        spy.subscribe("ssrms/v1/+/telemetry")
        other.publish("ssrms/v1/rack-02/telemetry", "hemlig")
        settle()
        assert spy.messages == []
    finally:
        spy.close()
        other.close()


def test_last_will_tillåts_på_nodens_eget_statusämne(backend):
    node = Client("rack-02", will=("ssrms/v1/rack-02/status", "offline"))
    assert node.accepted
    node.mqtt.loop_stop()
    node.mqtt.socket().close()  # avbrott utan DISCONNECT
    deadline = time.time() + 5
    while time.time() < deadline and ("ssrms/v1/rack-02/status", b"offline") not in backend.messages:
        time.sleep(0.05)
    assert ("ssrms/v1/rack-02/status", b"offline") in backend.messages
