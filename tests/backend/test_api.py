"""Webb-API, behörigheter och realtidskanal (FR-04, FR-05, FR-06, FR-08, FR-12, FR-13, FR-17)."""

import pytest
from helpers import PASSWORD, login, telemetry
from starlette.websockets import WebSocketDisconnect


def test_hälsokontroll_är_öppen(client):
    response = client.get("/api/health")
    assert response.status_code == 200
    assert response.json()["database"] == "ok"


@pytest.mark.parametrize("path", ["/api/overview", "/api/nodes", "/api/readings", "/api/alarms", "/api/thresholds"])
def test_api_kräver_inloggning(client, path):
    assert client.get(path).status_code == 401


def test_inloggning_och_utloggning(client):
    login(client, "admin")
    me = client.get("/api/auth/me").json()
    assert me == {"username": "admin", "role": "admin", "role_label": "Administratör"}
    cookie = client.cookies.get("ssrms_session")
    assert cookie
    client.post("/api/auth/logout")
    client.cookies.clear()
    assert client.get("/api/auth/me").status_code == 401


def test_sessionskakan_är_httponly_och_samesite_strict(client):
    response = client.post("/api/auth/login", json={"username": "admin", "password": PASSWORD})
    header = response.headers["set-cookie"].lower()
    assert "httponly" in header
    assert "samesite=strict" in header


def test_fel_lösenord_och_spärr(client):
    for _ in range(5):
        r = client.post("/api/auth/login", json={"username": "admin", "password": "fel-losenord"})
        assert r.status_code == 401
    r = client.post("/api/auth/login", json={"username": "admin", "password": PASSWORD})
    assert r.status_code == 429


def test_okänd_användare_ger_samma_svar_som_fel_lösenord(client):
    r = client.post("/api/auth/login", json={"username": "finns-inte", "password": "vad-som-helst"})
    assert r.status_code == 401
    assert r.json()["detail"] == "Fel användarnamn eller lösenord"


def test_översikt_visar_noder_och_rumsstatus(client, service):
    service.handle_telemetry("rack-01", telemetry(22.0, 40.0))
    login(client, "lasare")
    data = client.get("/api/overview").json()
    assert data["room"]["status"] == "ok"
    assert data["nodes"][0]["node_id"] == "rack-01"
    assert data["thresholds"]["temp_c"]["high_warn"] == 27.0


def test_historik_för_graf(client, service, clock):
    for i in range(5):
        service.handle_telemetry("rack-01", telemetry(20.0 + i, seq=i + 1))
        clock.advance(10)
    login(client, "lasare")
    data = client.get("/api/readings", params={"range": "1h"}).json()
    assert data["bucket_s"] == 10
    assert len(data["series"]["rack-01"]) == 5
    assert client.get("/api/readings", params={"range": "1år"}).status_code == 422


def test_läsare_får_inte_ändra_gränsvärden(client):
    login(client, "lasare")
    data = client.get("/api/thresholds").json()
    assert client.put("/api/thresholds", json=data).status_code == 403


def test_admin_ändrar_gränsvärden(client, publisher):
    login(client, "admin")
    data = client.get("/api/thresholds").json()
    data["temp_c"]["high_warn"] = 25.0
    r = client.put("/api/thresholds", json=data)
    assert r.status_code == 200
    assert r.json()["temp_c"]["high_warn"] == 25.0
    assert publisher.published[-1]["temp_c"]["high_warn"] == 25.0
    assert client.get("/api/audit").json()[0]["action"] == "thresholds.update"


def test_ogiltiga_gränsvärden_ger_422_med_förklaring(client):
    login(client, "admin")
    data = client.get("/api/thresholds").json()
    data["temp_c"]["low_warn"] = 40.0
    r = client.put("/api/thresholds", json=data)
    assert r.status_code == 422
    assert "ordningen" in r.json()["detail"]


def test_kvittering_kräver_drifttekniker(client, service):
    service.handle_telemetry("rack-01", telemetry(28.0))
    alarm_id = service.active_alarms()[0]["id"]
    login(client, "lasare")
    assert client.post(f"/api/alarms/{alarm_id}/ack").status_code == 403
    login(client, "tekniker")
    r = client.post(f"/api/alarms/{alarm_id}/ack")
    assert r.status_code == 200
    assert r.json()["acked_by"] == "tekniker"
    assert client.post("/api/alarms/9999/ack").status_code == 404


def test_larmhistorik(client, service):
    service.handle_telemetry("rack-01", telemetry(28.0, seq=1))
    service.handle_telemetry("rack-01", telemetry(22.0, seq=2))
    login(client, "lasare")
    history = client.get("/api/alarms").json()
    assert len(history) == 1 and history[0]["active"] is False
    assert client.get("/api/alarms", params={"state": "active"}).json() == []


def test_anrop_från_annat_ursprung_stoppas(client):
    login(client, "admin")
    r = client.post("/api/auth/logout", headers={"Origin": "http://elak.example"})
    assert r.status_code == 403


def test_säkerhetshuvuden(client):
    r = client.get("/api/health")
    assert r.headers["x-content-type-options"] == "nosniff"
    assert "frame-ancestors 'none'" in r.headers["content-security-policy"]


def test_dashboarden_serveras(client):
    r = client.get("/")
    assert r.status_code == 200
    assert "Serverrum" in r.text


def test_websocket_kräver_inloggning(client):
    with pytest.raises(WebSocketDisconnect):
        with client.websocket_connect("/api/ws") as ws:
            ws.receive_json()


def test_websocket_skickar_mätvärden_i_realtid(client, service):
    login(client, "lasare")
    with client.websocket_connect("/api/ws") as ws:
        service.handle_telemetry("rack-01", telemetry(23.0))
        seen = []
        while "reading" not in seen:
            event = ws.receive_json()
            seen.append(event["type"])
        assert event["node"]["last_temp_c"] == 23.0


def test_admin_tar_bort_tyst_nod(client, service, clock):
    service.handle_telemetry("rack-01", telemetry())
    login(client, "admin")
    assert client.delete("/api/nodes/rack-01").status_code == 409
    clock.advance(120)
    assert client.delete("/api/nodes/rack-01").status_code == 200
    assert client.delete("/api/nodes/rack-01").status_code == 404


def test_csv_export_kräver_inloggning(client):
    assert client.get("/api/readings.csv").status_code == 401


def test_csv_export_innehåller_alla_mätvärden_med_daggpunkt(client, service, clock):
    for i in range(3):
        service.handle_telemetry("rack-01", telemetry(25.0, rh=60.0, seq=i + 1))
        clock.advance(10)
    service.handle_telemetry("rack-02", telemetry(21.0, rh=40.0, seq=1))
    login(client, "lasare")  # även läsare får exportera

    response = client.get("/api/readings.csv", params={"range": "1h"})
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/csv")
    assert response.headers["content-disposition"] == 'attachment; filename="matvarden-1h.csv"'
    lines = response.text.splitlines()
    assert lines[0] == "tid_utc,nod,simulerad,temperatur_c,luftfuktighet_pct,daggpunkt_c"
    assert len(lines) == 1 + 4
    assert lines[1].split(",")[1:] == ["rack-01", "nej", "25.0", "60.0", "16.7"]
    assert lines[1].split(",")[0].endswith("Z")

    only = client.get("/api/readings.csv", params={"range": "1h", "node_id": "rack-02"}).text.splitlines()
    assert len(only) == 2 and only[1].split(",")[1] == "rack-02"
    assert client.get("/api/readings.csv", params={"range": "1år"}).status_code == 422


def test_csv_export_markerar_simulerad_data(client, service):
    service.handle_telemetry("sim-01", telemetry(22.0, sim=True))
    login(client, "lasare")
    rows = client.get("/api/readings.csv").text.splitlines()
    assert rows[1].split(",")[1:3] == ["sim-01", "ja"]


def test_noder_och_larm_har_daggpunkt_och_högsta_nivå(client, service, clock):
    service.handle_telemetry("rack-01", telemetry(33.0, rh=50.0, seq=1))
    clock.advance(10)
    service.handle_telemetry("rack-01", telemetry(28.0, rh=50.0, seq=2))
    login(client, "lasare")
    node = client.get("/api/nodes").json()[0]
    assert node["dew_point_c"] == 16.6  # 28 °C och 50 % RH, handräknat med Magnus-formeln
    (alarm,) = client.get("/api/alarms", params={"state": "active"}).json()
    assert alarm["severity"] == "warning"
    assert alarm["peak_severity"] == "critical"
