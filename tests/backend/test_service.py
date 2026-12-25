"""Hela flödet i MonitorService utan broker (FR-03, FR-07, FR-10, FR-14)."""

import json
from dataclasses import replace

from helpers import telemetry
from ssrms.service import MonitorService


def test_mätvärde_lagras_och_noden_blir_online(service, storage):
    assert service.handle_telemetry("rack-01", telemetry(22.5, 41.0)) is not None
    assert storage.count_readings() == 1
    node = service.nodes()[0]
    assert node["state"] == "online"
    assert node["last_temp_c"] == 22.5
    assert service.room_status()["status"] == "ok"


def test_ogiltig_telemetri_räknas_och_lagras_inte(service, storage):
    assert service.handle_telemetry("rack-01", b"{trasig") is None
    assert service.stats["rejected"] == 1
    assert storage.count_readings() == 0


def test_hög_temperatur_ger_larm_avisering_och_rumsstatus(service, notifier, storage):
    service.handle_telemetry("rack-01", telemetry(33.0))
    room = service.room_status()
    assert room["status"] == "critical"
    assert [c.kind for c in notifier.changes] == ["raised"]
    assert storage.active_alarms()[0].severity.key == "critical"


def test_tyst_nod_blir_okänd_och_ger_offline_larm(service, clock):
    service.handle_telemetry("rack-01", telemetry())
    clock.advance(61)
    service.check_timeouts()
    node = service.nodes()[0]
    assert node["state"] == "unknown"
    assert node["values_current"] is False
    assert [a["metric"] for a in service.active_alarms()] == ["offline"]
    # Ny data återställer larmet.
    service.handle_telemetry("rack-01", telemetry(seq=2))
    assert service.active_alarms() == []


def test_last_will_ger_frånkopplad_nod(service, clock):
    service.handle_telemetry("rack-01", telemetry())
    clock.advance(70)  # efter uppstartens grace-period
    service.handle_status("rack-01", b"offline")
    assert service.nodes()[0]["state"] == "offline"
    assert service.active_alarms()[0]["metric"] == "offline"


def test_inga_offline_larm_direkt_efter_serveromstart(settings, storage, clock):
    first = MonitorService(settings, storage, clock=clock)
    first.handle_telemetry("rack-01", telemetry())
    clock.advance(600)
    restarted = MonitorService(settings, storage, clock=clock)
    restarted.check_timeouts()
    assert restarted.active_alarms() == []
    clock.advance(61)
    restarted.check_timeouts()
    assert [a["metric"] for a in restarted.active_alarms()] == ["offline"]


def test_offline_meddelande_för_okänd_nod_ignoreras(service):
    service.handle_status("gammal-nod", b"offline")
    assert service.nodes() == []


def test_simulerad_data_märks_och_påverkar_inte_riktiga_rummet(service):
    service.handle_telemetry("rack-01", telemetry(22.0))
    service.handle_telemetry("sim-01", telemetry(40.0, sim=True))
    nodes = {n["node_id"]: n for n in service.nodes()}
    assert nodes["sim-01"]["simulated"] is True
    assert nodes["rack-01"]["simulated"] is False
    # Simulerat kritiskt larm finns, men rummet bedöms från den riktiga noden.
    assert any(a["simulated"] for a in service.active_alarms())
    assert service.room_status()["status"] == "ok"


def test_bara_simulerade_noder_ger_simulerad_rumsstatus(service):
    service.handle_telemetry("sim-01", telemetry(22.0, sim=True))
    assert service.room_status()["simulated"] is True


def test_simulerad_data_kan_spärras(settings, storage, clock):
    strict = MonitorService(replace(settings, allow_simulated=False), storage, clock=clock)
    assert strict.handle_telemetry("sim-01", telemetry(sim=True)) is None
    assert strict.stats["rejected_simulated"] == 1
    assert strict.nodes() == []


def test_riktig_och_simulerad_data_blandas_aldrig_på_samma_nod(service):
    service.handle_telemetry("rack-01", telemetry())
    assert service.handle_telemetry("rack-01", telemetry(sim=True)) is None
    assert service.stats["rejected_mixed"] == 1


def test_nya_gränsvärden_sparas_loggas_och_publiceras(service, storage, publisher):
    data = service.thresholds.to_dict()
    data["temp_c"]["high_warn"] = 26.0
    service.set_thresholds(data, "anna")
    assert storage.get_setting("thresholds")["temp_c"]["high_warn"] == 26.0
    assert publisher.published[-1]["temp_c"]["high_warn"] == 26.0
    assert "temp_c.high_warn: 27.0 -> 26.0" in storage.list_audit()[0]["detail"]
    service.handle_telemetry("rack-01", telemetry(26.5))
    assert service.active_alarms()[0]["severity"] == "warning"


def test_gränsvärden_överlever_omstart(settings, storage, clock):
    first = MonitorService(settings, storage, clock=clock)
    data = first.thresholds.to_dict()
    data["rh_pct"]["high_warn"] = 55.0
    first.set_thresholds(data, "anna")
    assert MonitorService(settings, storage, clock=clock).thresholds.rh_pct.high_warn == 55.0


def test_kvittering(service, storage):
    service.handle_telemetry("rack-01", telemetry(28.0))
    alarm_id = service.active_alarms()[0]["id"]
    acked = service.ack_alarm(alarm_id, "tekniker")
    assert acked["acked_by"] == "tekniker"
    assert storage.get_alarm(alarm_id).acked_by == "tekniker"


def test_borttagning_av_nod(service, clock, storage):
    service.handle_telemetry("rack-01", telemetry(28.0))
    try:
        service.remove_node("rack-01", "admin")
    except ValueError:
        pass
    else:
        raise AssertionError("en nod som är online ska inte gå att ta bort")
    clock.advance(120)
    assert service.remove_node("rack-01", "admin") is True
    assert service.nodes() == []
    assert service.active_alarms() == []
    assert storage.load_nodes() == []


def test_sekvensluckor_visas_per_nod(service):
    for seq in (1, 2, 6):
        service.handle_telemetry("rack-01", telemetry(seq=seq))
    assert service.nodes()[0]["seq_gaps"] == 3


def test_översikten_är_json_serialiserbar(service):
    service.handle_telemetry("rack-01", telemetry(28.0))
    json.dumps(service.overview())
