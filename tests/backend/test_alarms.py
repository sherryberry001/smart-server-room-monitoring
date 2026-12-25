"""Larmmotorn: nivåer, hysteres, eskalering och återställning (FR-07)."""

import pytest
from ssrms.alarms import OK_LEVEL, AlarmEngine, Level, classify, raw_level
from ssrms.domain import Reading, Severity, Thresholds

T = Thresholds.default()  # temp: 15 / 18 / 27 / 32, hysteres 0,5


def reading(temp=22.0, rh=40.0, ts=0.0, node="rack-01", sensor_ok=True, error=None):
    return Reading(node, ts, temp, rh, None, None, None, None, False, sensor_ok, error)


@pytest.mark.parametrize(
    "value, expected",
    [
        (22.0, OK_LEVEL),
        (27.0, Level(Severity.WARNING, "high")),
        (31.9, Level(Severity.WARNING, "high")),
        (32.0, Level(Severity.CRITICAL, "high")),
        (18.0, Level(Severity.WARNING, "low")),
        (15.0, Level(Severity.CRITICAL, "low")),
    ],
)
def test_rå_nivå(value, expected):
    assert raw_level(value, T.temp_c) == expected


def test_hysteres_håller_varning_tills_värdet_passerat_gränsen_med_marginal():
    warn = Level(Severity.WARNING, "high")
    assert classify(26.6, T.temp_c, warn) == warn  # inom hysteresen
    assert classify(26.4, T.temp_c, warn) == OK_LEVEL


def test_hysteres_från_kritisk_går_via_varning():
    crit = Level(Severity.CRITICAL, "high")
    assert classify(31.8, T.temp_c, crit) == crit
    assert classify(31.4, T.temp_c, crit) == Level(Severity.WARNING, "high")
    # Långt under varningsgränsen men inom hysteresen för varning.
    assert classify(26.7, T.temp_c, crit) == Level(Severity.WARNING, "high")


def test_hysteres_på_låg_sida():
    warn_low = Level(Severity.WARNING, "low")
    assert classify(18.3, T.temp_c, warn_low) == warn_low
    assert classify(18.6, T.temp_c, warn_low) == OK_LEVEL


def test_sidbyte_gäller_direkt():
    assert classify(14.0, T.temp_c, Level(Severity.WARNING, "high")) == Level(Severity.CRITICAL, "low")


def test_larm_skapas_eskaleras_och_återställs():
    engine = AlarmEngine(T)
    assert engine.evaluate_reading(reading(22.0, ts=0)) == []

    raised = engine.evaluate_reading(reading(28.0, ts=10))
    assert [c.kind for c in raised] == ["raised"]
    assert raised[0].alarm.severity == Severity.WARNING
    assert "Hög temperatur: 28,0 °C" in raised[0].alarm.message

    escalated = engine.evaluate_reading(reading(33.0, ts=20))
    assert [c.kind for c in escalated] == ["escalated"]
    assert escalated[0].alarm is raised[0].alarm
    assert escalated[0].alarm.peak_value == 33.0

    assert [c.kind for c in engine.evaluate_reading(reading(30.0, ts=30))] == ["deescalated"]
    cleared = engine.evaluate_reading(reading(25.0, ts=40))
    assert [c.kind for c in cleared] == ["cleared"]
    assert cleared[0].alarm.cleared_at == 40
    assert cleared[0].alarm.peak_value == 33.0
    assert engine.active == {}


def test_pendlande_värde_ger_bara_ett_larm():
    engine = AlarmEngine(T)
    kinds = []
    for i, temp in enumerate([26.9, 27.1, 26.8, 27.2, 26.7, 27.0, 26.6]):
        kinds += [c.kind for c in engine.evaluate_reading(reading(temp, ts=i))]
    assert kinds == ["raised"]


def test_temperatur_och_fukt_larmar_var_för_sig():
    engine = AlarmEngine(T)
    changes = engine.evaluate_reading(reading(28.0, 65.0))
    assert sorted(c.alarm.metric for c in changes) == ["rh_pct", "temp_c"]


def test_sensorfel_ger_larm_som_återställs():
    engine = AlarmEngine(T)
    raised = engine.evaluate_reading(reading(None, None, sensor_ok=False, error="timeout"))
    assert [(c.kind, c.alarm.metric) for c in raised] == [("raised", "sensor")]
    assert "timeout" in raised[0].alarm.message
    cleared = engine.evaluate_reading(reading(22.0, 40.0, ts=5))
    assert [(c.kind, c.alarm.metric) for c in cleared] == [("cleared", "sensor")]


def test_eskalering_nollställer_kvittering():
    engine = AlarmEngine(T)
    alarm = engine.evaluate_reading(reading(28.0))[0].alarm
    alarm.acked_at, alarm.acked_by = 5.0, "anna"
    engine.evaluate_reading(reading(33.0, ts=10))
    assert alarm.acked_at is None


def test_aktiva_larm_laddas_om_efter_omstart():
    first = AlarmEngine(T)
    alarm = first.evaluate_reading(reading(28.0))[0].alarm
    alarm.id = 1
    second = AlarmEngine(T)
    second.load_active([alarm])
    # Samma läge ska inte skapa ett nytt larm efter omstart.
    assert second.evaluate_reading(reading(28.5, ts=10)) == []


def test_larmet_minns_den_högsta_nivån_det_nått():
    """Iakttagelse O-01: ett larm som gått från kritiskt till varning ska visa kritiskt som högsta nivå."""
    engine = AlarmEngine(T)
    alarm = engine.evaluate_reading(reading(28.0, ts=0))[0].alarm
    assert (alarm.severity, alarm.peak_severity) == (Severity.WARNING, Severity.WARNING)

    engine.evaluate_reading(reading(33.0, ts=10))
    assert (alarm.severity, alarm.peak_severity) == (Severity.CRITICAL, Severity.CRITICAL)

    engine.evaluate_reading(reading(30.0, ts=20))
    assert alarm.severity == Severity.WARNING
    assert alarm.peak_severity == Severity.CRITICAL

    cleared = engine.evaluate_reading(reading(25.0, ts=30))[0].alarm
    assert cleared.peak_severity == Severity.CRITICAL
    data = cleared.to_dict()
    assert data["peak_severity"] == "critical"
    assert data["peak_severity_label"] == "KRITISK"
    assert data["severity"] == "warning"


def test_larm_som_aldrig_eskalerat_har_samma_högsta_nivå_som_nivå():
    engine = AlarmEngine(T)
    alarm = engine.evaluate_reading(reading(28.0, ts=0))[0].alarm
    cleared = engine.evaluate_reading(reading(25.0, ts=10))[0].alarm
    assert cleared.peak_severity == alarm.severity == Severity.WARNING
