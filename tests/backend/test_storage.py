"""SQLite-lagringen (FR-03, FR-08)."""

from ssrms.alarms import Alarm
from ssrms.domain import Reading, Severity
from ssrms.nodes import NodeInfo


def reading(ts, temp, rh=40.0, node="rack-01"):
    return Reading(node, ts, temp, rh, 1, 10, -60, "0.1.0", False, True)


def test_mätvärden_sparas_och_grupperas_per_intervall(storage):
    info = NodeInfo("rack-01", first_seen=0)
    for ts, temp in [(0, 20.0), (30, 22.0), (60, 24.0), (90, 30.0)]:
        storage.record(info, reading(ts, temp))
    series = storage.query_series(0, 100, 60, "rack-01")
    assert series == {"rack-01": [[0.0, 21.0, 22.0, 40.0, 40.0], [60.0, 27.0, 30.0, 40.0, 40.0]]}


def test_sensorfel_sparas_inte_som_mätvärde(storage):
    info = NodeInfo("rack-01")
    storage.record(info, Reading("rack-01", 0, None, None, 1, 1, None, None, False, False, "timeout"))
    assert storage.count_readings() == 0
    assert [n.node_id for n in storage.load_nodes()] == ["rack-01"]


def test_gamla_mätvärden_rensas(storage):
    info = NodeInfo("rack-01")
    storage.record(info, reading(10, 20.0))
    storage.record(info, reading(1000, 20.0))
    assert storage.purge_readings(500) == 1
    assert storage.count_readings() == 1


def test_noder_sparas_och_läses_tillbaka(storage):
    info = NodeInfo("rack-01", simulated=False, first_seen=1, last_seen=2, fw="0.1.0", seq_gaps=3)
    storage.record(info, None)
    loaded = storage.load_nodes()[0]
    assert loaded.fw == "0.1.0" and loaded.seq_gaps == 3 and loaded.simulated is False


def test_larm_sparas_och_uppdateras(storage):
    alarm = Alarm("rack-01", "temp_c", Severity.WARNING, "high", "Hög temperatur", 10, 10, peak_value=28.0)
    storage.save_alarm(alarm)
    assert alarm.id is not None
    assert [a.id for a in storage.active_alarms()] == [alarm.id]
    alarm.cleared_at = 20
    storage.save_alarm(alarm)
    assert storage.active_alarms() == []
    assert storage.get_alarm(alarm.id).cleared_at == 20


def test_inställningar_och_granskningslogg(storage):
    storage.set_setting("thresholds", {"a": 1}, "anna")
    assert storage.get_setting("thresholds") == {"a": 1}
    storage.audit("anna", "thresholds.update", "temp_c.high_warn: 27 -> 26")
    assert storage.list_audit()[0]["action"] == "thresholds.update"


def test_användare(storage):
    storage.upsert_user("anna", "hash", "admin")
    assert storage.get_user("anna")["role"] == "admin"
    storage.upsert_user("anna", "hash2", "viewer")
    assert storage.get_user("anna")["role"] == "viewer"
    assert storage.delete_user("anna") is True
    assert storage.get_user("anna") is None
