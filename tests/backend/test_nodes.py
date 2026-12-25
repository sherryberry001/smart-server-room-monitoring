"""Nodregistret: online, okänd och frånkopplad (FR-10, FR-16)."""

from ssrms.domain import Reading
from ssrms.nodes import NodeRegistry, NodeState


def reading(seq, ts, node="rack-01"):
    return Reading(node, ts, 22.0, 40.0, seq, seq * 10, -60, "0.1.0", False, True)


def test_ny_nod_blir_online_vid_data(clock):
    reg = NodeRegistry(60, clock)
    reg.observe_reading(reading(1, clock()))
    assert reg.state_of("rack-01") == NodeState.ONLINE


def test_tyst_nod_blir_okänd_efter_tidsgränsen(clock):
    reg = NodeRegistry(60, clock)
    reg.observe_reading(reading(1, clock()))
    clock.advance(59)
    assert reg.state_of("rack-01") == NodeState.ONLINE
    clock.advance(2)
    assert reg.state_of("rack-01") == NodeState.UNKNOWN


def test_last_will_ger_frånkopplad_direkt(clock):
    reg = NodeRegistry(60, clock)
    reg.observe_reading(reading(1, clock()))
    reg.observe_status("rack-01", "offline", clock(), False)
    assert reg.state_of("rack-01") == NodeState.OFFLINE


def test_ny_data_efter_frånkoppling_ger_online(clock):
    reg = NodeRegistry(60, clock)
    reg.observe_status("rack-01", "offline", clock(), False)
    reg.observe_reading(reading(1, clock()))
    assert reg.state_of("rack-01") == NodeState.ONLINE


def test_okända_värden_visas_inte_som_aktuella(clock):
    reg = NodeRegistry(60, clock)
    info = reg.observe_reading(reading(1, clock()))
    clock.advance(120)
    data = info.to_dict(clock(), 60)
    assert data["state"] == "unknown"
    assert data["state_label"] == "Okänd"
    assert data["values_current"] is False


def test_sekvensluckor_och_omstarter_räknas(clock):
    reg = NodeRegistry(60, clock)
    for seq in (1, 2, 5, 6):
        info = reg.observe_reading(reading(seq, clock()))
    assert info.seq_gaps == 2
    reg.observe_reading(reading(1, clock()))
    assert info.restarts == 1


def test_återställd_nod_har_ingen_gammal_mqtt_status(clock):
    reg = NodeRegistry(60, clock)
    info = reg.observe_reading(reading(1, clock()))
    reg2 = NodeRegistry(60, clock)
    reg2.restore(info)
    assert reg2.get("rack-01").mqtt_status is None


def test_nodens_data_innehåller_daggpunkt(clock):
    reg = NodeRegistry(60, clock)
    info = reg.observe_reading(Reading("rack-01", clock(), 25.0, 60.0, 1, 10, -60, "0.1.0", False, True))
    assert info.to_dict(clock(), 60)["dew_point_c"] == 16.7
    # En nod som aldrig har skickat värden har ingen daggpunkt.
    assert (
        NodeRegistry(60, clock).observe_status("rack-02", "online", clock(), False).to_dict(clock(), 60)["dew_point_c"]
        is None
    )
