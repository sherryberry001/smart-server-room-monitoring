"""Validering av telemetri och gränsvärden (FR-02, FR-06, FR-14)."""

import json

import pytest
from helpers import telemetry
from ssrms.domain import PayloadError, ThresholdError, Thresholds, dew_point_c, parse_telemetry


def test_giltig_telemetri_tolkas():
    r = parse_telemetry("rack-01", telemetry(23.456, 41.2, seq=7), 1000.0)
    assert r.node_id == "rack-01"
    assert r.temp_c == 23.46
    assert r.rh_pct == 41.2
    assert r.seq == 7
    assert r.ts == 1000.0
    assert r.simulated is False
    assert r.sensor_ok is True


@pytest.mark.parametrize(
    "payload",
    [
        b"inte json",
        b"[1, 2, 3]",
        json.dumps({"v": 2, "temp_c": 20, "rh_pct": 40}).encode(),
        json.dumps({"temp_c": "varmt", "rh_pct": 40}).encode(),
        json.dumps({"temp_c": 20}).encode(),
        json.dumps({"temp_c": 120, "rh_pct": 40}).encode(),
        json.dumps({"temp_c": 20, "rh_pct": 140}).encode(),
        json.dumps({"temp_c": True, "rh_pct": 40}).encode(),
        json.dumps({"temp_c": 20, "rh_pct": 40, "rssi_dbm": 10}).encode(),
        json.dumps({"temp_c": 20, "rh_pct": 40, "sim": "ja"}).encode(),
        b"{" + b" " * 2000 + b"}",
    ],
)
def test_ogiltig_telemetri_avvisas(payload):
    with pytest.raises(PayloadError):
        parse_telemetry("rack-01", payload, 0)


@pytest.mark.parametrize("node_id", ["A", "Rack-01", "rack_01", "config", "-rack", "x" * 40, "rack/01"])
def test_ogiltiga_nod_id_avvisas(node_id):
    with pytest.raises(PayloadError):
        parse_telemetry(node_id, telemetry(), 0)


def test_sensorfel_kraver_inga_varden():
    r = parse_telemetry("rack-01", json.dumps({"sensor_ok": False, "error": "timeout", "seq": 3}).encode(), 0)
    assert r.sensor_ok is False
    assert r.temp_c is None and r.rh_pct is None
    assert r.error == "timeout"


def test_simuleringsflaggan_och_sim_prefix_markerar_simulerad_data():
    assert parse_telemetry("rack-01", telemetry(sim=True), 0).simulated is True
    # Prefixet sim- räcker, även om flaggan glömts bort.
    assert parse_telemetry("sim-01", telemetry(), 0).simulated is True


def test_standardgranser_ar_giltiga():
    t = Thresholds.default().validate()
    assert t.temp_c.high_warn == 27.0


def test_gransvarden_rundresa_via_dict():
    t = Thresholds.default()
    assert Thresholds.from_dict(t.to_dict()) == t


def test_gransvarden_maste_vara_ordnade():
    data = Thresholds.default().to_dict()
    data["temp_c"]["high_warn"] = 35.0  # högre än kritisk gräns
    with pytest.raises(ThresholdError, match="ordningen"):
        Thresholds.from_dict(data)


@pytest.mark.parametrize(
    "mutate",
    [
        lambda d: d["rh_pct"].update(high_crit=150),
        lambda d: d["temp_c"].update(hysteresis=-1),
        lambda d: d["temp_c"].update(hysteresis=50),
        lambda d: d["temp_c"].pop("low_crit"),
        lambda d: d["rh_pct"].update(low_warn="lågt"),
        lambda d: d.pop("rh_pct"),
    ],
)
def test_ogiltiga_gransvarden_avvisas(mutate):
    data = Thresholds.default().to_dict()
    mutate(data)
    with pytest.raises(ThresholdError):
        Thresholds.from_dict(data)


@pytest.mark.parametrize(
    "temp, rh, expected",
    [
        (20.0, 50.0, 9.3),  # värden ur vanliga daggpunktstabeller
        (25.0, 60.0, 16.7),
        (30.0, 70.0, 23.9),
        (22.5, 100.0, 22.5),  # mättad luft: daggpunkten är lika med temperaturen
    ],
)
def test_daggpunkt_stämmer_med_referensvärden(temp, rh, expected):
    assert dew_point_c(temp, rh) == expected


def test_daggpunkt_klarar_noll_procent_och_saknade_värden():
    assert dew_point_c(22.0, 0.0) == dew_point_c(22.0, 1.0)
    assert dew_point_c(None, 40.0) is None
    assert dew_point_c(22.0, None) is None
