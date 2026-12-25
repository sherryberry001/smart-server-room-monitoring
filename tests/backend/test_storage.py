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


def test_högsta_nivån_sparas_och_läses_tillbaka(storage):
    alarm = Alarm("rack-01", "temp_c", Severity.WARNING, "high", "Varning", 10.0, 10.0, peak_severity=Severity.CRITICAL)
    storage.save_alarm(alarm)
    loaded = storage.get_alarm(alarm.id)
    assert loaded.severity == Severity.WARNING
    assert loaded.peak_severity == Severity.CRITICAL


def test_databas_från_version_1_får_högsta_nivå_när_den_öppnas(tmp_path):
    """En databas som skapades före kolumnen peak_severity ska uppdateras utan dataförlust."""
    import sqlite3

    path = tmp_path / "gammal.db"
    conn = sqlite3.connect(path)
    conn.executescript(
        """
        CREATE TABLE alarms (
            id INTEGER PRIMARY KEY, node_id TEXT NOT NULL, metric TEXT NOT NULL, severity TEXT NOT NULL,
            side TEXT, message TEXT NOT NULL, raised_at REAL NOT NULL, updated_at REAL NOT NULL,
            cleared_at REAL, acked_at REAL, acked_by TEXT, peak_value REAL, simulated INTEGER NOT NULL DEFAULT 0
        );
        INSERT INTEGER_PLACEHOLDER
        """.replace(
            "INSERT INTEGER_PLACEHOLDER",
            "INSERT INTO alarms (node_id, metric, severity, side, message, raised_at, updated_at, peak_value) "
            "VALUES ('rack-01', 'temp_c', 'critical', 'high', 'Gammalt larm', 1.0, 2.0, 33.5);",
        )
    )
    conn.commit()
    conn.close()

    from ssrms.storage import Storage

    storage = Storage(path)
    try:
        (alarm,) = storage.list_alarms()
        assert alarm.message == "Gammalt larm"
        assert alarm.peak_value == 33.5
        assert alarm.peak_severity == Severity.CRITICAL
    finally:
        storage.close()


def test_export_läser_alla_mätvärden_i_ordning_över_flera_omgångar(storage):
    info = NodeInfo("rack-01")
    other = NodeInfo("rack-02")
    for ts in range(0, 50):
        storage.record(info, reading(ts, 20.0 + ts / 10))
    # Flera rader med samma tidsstämpel får inte tappas bort mellan omgångarna.
    for _ in range(3):
        storage.record(other, reading(25, 30.0, node="rack-02"))

    rows = list(storage.iter_readings(10, 40, chunk=7))
    assert [r[0] for r in rows] == sorted(r[0] for r in rows)
    assert len(rows) == (31 + 3)
    assert rows[0][0] == 10
    assert rows[-1][0] == 40

    only_rack02 = list(storage.iter_readings(0, 100, "rack-02", chunk=2))
    assert len(only_rack02) == 3
    assert {r[1] for r in only_rack02} == {"rack-02"}
    assert list(storage.iter_readings(1000, 2000)) == []
