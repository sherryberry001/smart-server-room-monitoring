"""Nodens huvudloop med låtsashårdvara (FR-02, FR-09, FR-10, FR-11).

Testerna styr tiden själva och kör loopen ett varv i taget. På så sätt
kan återanslutning och LED-beteende testas på några millisekunder.
"""

import json
from types import SimpleNamespace

import pytest
from ssrms_node import logic
from ssrms_node.app import NodeApp

CFG = SimpleNamespace(
    TOPIC_ROOT="ssrms/v1",
    READ_INTERVAL_S=10,
    SENSOR_FAILURES_BEFORE_ERROR=3,
    MQTT_KEEPALIVE_S=30,
    WIFI_CONNECT_TIMEOUT_S=20,
)


class Clock:
    def __init__(self):
        self.ms = 0

    def ticks_ms(self):
        return self.ms

    @staticmethod
    def ticks_diff(a, b):
        return a - b

    @staticmethod
    def ticks_add(a, b):
        return a + b

    def time(self):
        return self.ms / 1000


class Led:
    def __init__(self):
        self.color = None

    def set(self, color):
        self.color = color


class Sensor:
    def __init__(self):
        self.values = (22.0, 40.0)
        self.fail = False

    def read(self):
        if self.fail:
            raise OSError(110)
        return self.values


class Wifi:
    def __init__(self, connect_after_ms=0, clock=None):
        self.up = False
        self.connect_after_ms = connect_after_ms
        self.clock = clock
        self.started_at = None
        self.attempts = 0

    def connected(self):
        if not self.up and self.started_at is not None:
            self.up = self.clock.ms - self.started_at >= self.connect_after_ms
        return self.up

    def start_connect(self):
        self.attempts += 1
        self.started_at = self.clock.ms

    def rssi(self):
        return -58


class Broker:
    """Samlar allt som publiceras och kan låtsas vara nere."""

    def __init__(self):
        self.up = True
        self.published = []
        self.wills = []
        self.connections = 0
        self.callback = None


class Sock:
    def __init__(self):
        self.closed = False

    def close(self):
        self.closed = True


class Client:
    def __init__(self, broker, client_id):
        self.broker = broker
        self.client_id = client_id
        self.sock = Sock()

    def set_last_will(self, topic, msg, retain=False, qos=0):
        self.broker.wills.append((topic, msg, retain))

    def set_callback(self, cb):
        self.broker.callback = cb

    def connect(self):
        if not self.broker.up:
            raise OSError(113)
        self.broker.connections += 1

    def publish(self, topic, msg, retain=False, qos=0):
        if not self.broker.up:
            raise OSError(104)
        self.broker.published.append((topic, msg, retain))

    def subscribe(self, topic, qos=0):
        pass

    def check_msg(self):
        if not self.broker.up:
            raise OSError(104)

    def ping(self):
        pass


@pytest.fixture
def rig():
    clock = Clock()
    broker = Broker()
    led = Led()
    sensor = Sensor()
    wifi = Wifi(connect_after_ms=1000, clock=clock)
    logs = []
    app = NodeApp(
        CFG,
        "rack-01",
        led,
        sensor,
        wifi,
        lambda cid: Client(broker, cid),
        clock,
        log=logs.append,
    )

    def run(seconds, step_ms=100):
        for _ in range(int(seconds * 1000 / step_ms)):
            app.step()
            clock.ms += step_ms

    return SimpleNamespace(app=app, clock=clock, broker=broker, led=led, sensor=sensor, wifi=wifi, run=run, logs=logs)


def telemetry(broker):
    return [json.loads(m) for t, m, _ in broker.published if t.endswith("/telemetry")]


def test_uppstart_ansluter_och_skickar_online_och_mätvärden(rig):
    rig.run(0.1)
    assert rig.led.color == logic.BLUE or rig.led.color is not None
    rig.run(2)
    assert rig.broker.connections == 1
    assert rig.broker.wills == [("ssrms/v1/rack-01/status", b"offline", True)]
    assert ("ssrms/v1/rack-01/status", b"online", True) in rig.broker.published
    rig.run(10)
    data = telemetry(rig.broker)
    assert data and data[-1]["temp_c"] == 22.0 and data[-1]["sensor_ok"] is True
    assert rig.led.color == logic.GREEN


def test_mäter_med_inställt_intervall(rig):
    rig.run(61)
    # Första mätningen sker direkt men publiceras innan MQTT är uppe,
    # därefter en var tionde sekund.
    assert len(telemetry(rig.broker)) == 6
    seqs = [d["seq"] for d in telemetry(rig.broker)]
    assert seqs == sorted(seqs)


def test_led_visar_varning_och_kritiskt(rig):
    rig.run(3)
    rig.sensor.values = (28.0, 40.0)
    rig.run(11)
    assert rig.led.color == logic.YELLOW
    rig.sensor.values = (33.0, 40.0)
    rig.run(11)
    assert rig.led.color == logic.RED


def test_tappad_broker_ger_blinkande_led_och_återanslutning(rig):
    rig.run(3)
    rig.broker.up = False
    rig.run(11)
    assert rig.app.client is None
    colors = set()
    for _ in range(12):
        rig.run(0.1)
        colors.add(rig.led.color)
    assert colors == {logic.GREEN, logic.OFF}  # blinkar grönt
    rig.broker.up = True
    rig.run(70)
    assert rig.app.client is not None
    assert rig.broker.connections == 2
    assert rig.led.color == logic.GREEN


def test_återförsöken_glesas_ut_när_brokern_är_nere(rig):
    rig.broker.up = False
    rig.run(40)
    failures = [line for line in rig.logs if "misslyckades" in line]
    # 1 + 2 + 4 + 8 + 16 s ryms på 40 s, alltså inte ett försök per varv.
    assert 4 <= len(failures) <= 6


def test_wifi_tappas_kopplar_ner_mqtt_och_ansluter_igen(rig):
    rig.run(3)
    rig.wifi.up = False
    rig.wifi.started_at = None
    rig.run(0.2)
    assert rig.app.client is None
    rig.run(5)
    assert rig.wifi.attempts == 2
    assert rig.app.client is not None


def test_enstaka_sensorfel_tystas_men_tre_i_rad_rapporteras(rig):
    rig.run(3)
    rig.sensor.fail = True
    rig.run(10)
    assert all(d["sensor_ok"] for d in telemetry(rig.broker))
    rig.run(20)
    last = telemetry(rig.broker)[-1]
    assert last["sensor_ok"] is False and last["error"] == "timeout"
    assert rig.led.color == logic.MAGENTA
    rig.sensor.fail = False
    rig.run(10)
    assert telemetry(rig.broker)[-1]["sensor_ok"] is True
    assert rig.led.color == logic.GREEN


def test_nya_gränsvärden_från_servern_ändrar_led(rig):
    rig.sensor.values = (25.5, 40.0)
    rig.run(3)
    assert rig.led.color == logic.GREEN
    thresholds = {
        "temp_c": {"low_crit": 10, "low_warn": 16, "high_warn": 25, "high_crit": 30},
        "rh_pct": {"low_crit": 10, "low_warn": 20, "high_warn": 55, "high_crit": 65},
    }
    rig.broker.callback(b"ssrms/v1/config/thresholds", json.dumps(thresholds).encode())
    rig.run(0.1)
    assert rig.led.color == logic.YELLOW
