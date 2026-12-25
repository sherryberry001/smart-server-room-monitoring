"""Nodens rena logik, körd i vanlig Python (FR-01, FR-09, FR-11)."""

import json

import pytest
from ssrms_node import logic


def test_ämnen():
    t = logic.topics("ssrms/v1", "rack-01")
    assert t == {
        "telemetry": "ssrms/v1/rack-01/telemetry",
        "status": "ssrms/v1/rack-01/status",
        "thresholds": "ssrms/v1/config/thresholds",
    }


@pytest.mark.parametrize(
    "temp, rh, expected",
    [
        (22.0, 40.0, logic.OK),
        (27.0, 40.0, logic.WARNING),
        (22.0, 65.0, logic.WARNING),
        (33.0, 40.0, logic.CRITICAL),
        (22.0, 10.0, logic.CRITICAL),
        (28.0, 75.0, logic.CRITICAL),
    ],
)
def test_lokal_bedömning(temp, rh, expected):
    assert logic.evaluate(temp, rh, logic.DEFAULT_THRESHOLDS) == expected


def test_utan_mätvärde_är_nivån_ok():
    assert logic.evaluate(None, None, logic.DEFAULT_THRESHOLDS) == logic.OK


def test_gränsvärden_från_servern_tolkas():
    raw = json.dumps(
        {
            "v": 1,
            "temp_c": {"low_crit": 10, "low_warn": 16, "high_warn": 25, "high_crit": 30, "hysteresis": 0.5},
            "rh_pct": {"low_crit": 10, "low_warn": 20, "high_warn": 55, "high_crit": 65, "hysteresis": 2},
        }
    ).encode()
    t = logic.parse_thresholds(raw, logic.DEFAULT_THRESHOLDS)
    assert t["temp_c"]["high_warn"] == 25.0
    assert logic.evaluate(26.0, 40.0, t) == logic.WARNING


@pytest.mark.parametrize(
    "raw",
    [
        b"trasig",
        b"{}",
        json.dumps({"temp_c": {"low_crit": 30, "low_warn": 20, "high_warn": 25, "high_crit": 35}}).encode(),
    ],
)
def test_ogiltiga_gränsvärden_behåller_de_gamla(raw):
    current = logic.DEFAULT_THRESHOLDS
    assert logic.parse_thresholds(raw, current) is current


@pytest.mark.parametrize(
    "level, connected, sensor_ok, booting, expected",
    [
        (logic.OK, True, True, False, (logic.GREEN, 0)),
        (logic.WARNING, True, True, False, (logic.YELLOW, 0)),
        (logic.CRITICAL, True, True, False, (logic.RED, 0)),
        (logic.CRITICAL, False, True, False, (logic.RED, logic.BLINK_MS)),
        (logic.OK, True, False, False, (logic.MAGENTA, 0)),
        (logic.OK, False, True, True, (logic.BLUE, 0)),
    ],
)
def test_led_mönster(level, connected, sensor_ok, booting, expected):
    assert logic.led_pattern(level, connected, sensor_ok, booting) == expected


def test_blinkning_växlar_varje_halvsekund():
    pattern = (logic.RED, 500)
    assert logic.led_color_at(pattern, 0) == logic.RED
    assert logic.led_color_at(pattern, 499) == logic.RED
    assert logic.led_color_at(pattern, 500) == logic.OFF
    assert logic.led_color_at(pattern, 1000) == logic.RED


def test_backoff_fördubblas_och_har_tak():
    b = logic.Backoff(1000, 8000)
    assert [b.next_delay_ms() for _ in range(6)] == [1000, 2000, 4000, 8000, 8000, 8000]
    b.reset()
    assert b.next_delay_ms() == 1000


def test_backoff_med_spridning_håller_sig_inom_ramarna():
    b = logic.Backoff(1000, 60000, rand=lambda n: n - 1)
    delay = b.next_delay_ms()
    assert 750 < delay <= 1000


def test_sensorfel_räknas_först_efter_tre_i_rad():
    f = logic.FailureCounter(3)
    assert f.record(False) is False
    assert f.record(False) is False
    assert f.record(True) is False
    assert [f.record(False) for _ in range(3)] == [False, False, True]


def test_telemetrimeddelande_matchar_serverns_format():
    data = json.loads(logic.build_telemetry(5, 50.7, "0.1.0", temp=22.456, rh=41.04, rssi=-61))
    assert data == {
        "v": 1,
        "seq": 5,
        "uptime_s": 50,
        "fw": "0.1.0",
        "sim": False,
        "rssi_dbm": -61,
        "sensor_ok": True,
        "temp_c": 22.5,
        "rh_pct": 41.0,
    }


def test_telemetri_vid_sensorfel():
    data = json.loads(logic.build_telemetry(6, 60, "0.1.0", error="timeout"))
    assert data["sensor_ok"] is False and data["error"] == "timeout"
    assert "temp_c" not in data


def test_nodens_meddelande_godkänns_av_servern():
    """Kontrakt mellan firmware och backend: samma format på båda sidor."""
    from ssrms.domain import parse_telemetry

    payload = logic.build_telemetry(7, 70, "0.1.0", temp=23.0, rh=45.0, rssi=-55).encode()
    reading = parse_telemetry("rack-01", payload, 0)
    assert reading.temp_c == 23.0 and reading.rssi_dbm == -55 and reading.simulated is False
    error_payload = logic.build_telemetry(8, 80, "0.1.0", error="läsfel").encode()
    assert parse_telemetry("rack-01", error_payload, 0).sensor_ok is False
