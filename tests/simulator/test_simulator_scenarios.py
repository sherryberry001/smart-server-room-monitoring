"""Simulatorns scenarier och att simulerad data alltid märks (FR-14)."""

import random

import pytest
from scenarios import CYCLE_S, SCENARIOS, Sample, build_payload, sample, scenario_for
from ssrms.domain import parse_telemetry


def series(scenario, seconds=CYCLE_S, step=5):
    rng = random.Random(1)
    return [(t, sample(scenario, t, rng)) for t in range(0, seconds, step)]


@pytest.mark.parametrize("scenario", SCENARIOS)
def test_alla_värden_ligger_inom_giltigt_område(scenario):
    for _, s in series(scenario, 3 * CYCLE_S):
        assert -40 <= s.temp_c <= 80
        assert 0 <= s.rh_pct <= 100


def test_normal_håller_sig_inom_gränserna():
    assert all(18 < s.temp_c < 27 and 25 < s.rh_pct < 60 for _, s in series("normal"))


def test_kylfel_passerar_varning_och_kritisk_gräns_och_återhämtar_sig():
    points = series("kylfel")
    first_warn = next(t for t, s in points if s.temp_c >= 27)
    first_crit = next(t for t, s in points if s.temp_c >= 32)
    assert 60 < first_warn < first_crit < 420
    assert points[-1][1].temp_c < 25


def test_sensorfel_och_bortfall_har_en_tydlig_period():
    assert {t for t, s in series("sensorfel") if not s.sensor_ok} == set(range(60, 150, 5))
    assert {t for t, s in series("bortfall") if not s.online} == set(range(60, 150, 5))


def test_demo_ger_olika_scenarier_per_nod():
    assert [scenario_for(i, "demo") for i in range(3)] == ["normal", "kylfel", "bortfall"]
    assert scenario_for(5, "kylfel") == "kylfel"


def test_okänt_scenario_avvisas():
    with pytest.raises(ValueError):
        sample("jordbävning", 0, random.Random())


def test_simulerad_payload_godkänns_och_märks_av_servern():
    reading = parse_telemetry("sim-01", build_payload(Sample(23.0, 41.0), 3, 15), 0)
    assert reading.simulated is True
    assert reading.temp_c == 23.0
    error = parse_telemetry("sim-01", build_payload(Sample(23.0, 41.0, sensor_ok=False), 4, 20), 0)
    assert error.sensor_ok is False and error.simulated is True


def test_klient_id_är_unikt_per_anslutning():
    from simulate import client_id_for

    first, second = client_id_for("sim-01"), client_id_for("sim-01")
    assert first != second
    assert first.startswith("sim-01-")
