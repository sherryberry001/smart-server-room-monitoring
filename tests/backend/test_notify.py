"""Avisering via webhook, mot en lokal HTTP-server i testet."""

from __future__ import annotations

import json
import queue
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest
from ssrms.alarms import Alarm, AlarmChange
from ssrms.domain import Severity
from ssrms.notify import WebhookNotifier, format_message


def make_change(kind: str = "raised", simulated: bool = False) -> AlarmChange:
    alarm = Alarm(
        node_id="rack-01",
        metric="temp_c",
        severity=Severity.CRITICAL,
        side="high",
        message="Kritiskt hög temperatur: 33,0 °C (gräns 32,0 °C)",
        raised_at=1_800_000_000.0,
        updated_at=1_800_000_000.0,
        simulated=simulated,
    )
    return AlarmChange(kind, alarm)


@pytest.fixture
def receiver():
    """En HTTP-server som lägger varje mottagen POST i en kö."""
    received: queue.Queue = queue.Queue()

    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):  # noqa: N802 - namnet bestäms av http.server
            body = self.rfile.read(int(self.headers["Content-Length"]))
            received.put((self.headers["Content-Type"], body))
            self.send_response(204)
            self.end_headers()

        def log_message(self, *args):
            pass

    server = HTTPServer(("127.0.0.1", 0), Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    yield f"http://127.0.0.1:{server.server_port}/hook", received
    server.shutdown()
    server.server_close()


def test_meddelandet_innehåller_nivå_nod_och_orsak():
    assert format_message(make_change()) == ("[LARM KRITISK] rack-01: Kritiskt hög temperatur: 33,0 °C (gräns 32,0 °C)")
    assert format_message(make_change("cleared")).startswith("[ÅTERSTÄLLT] rack-01")
    assert format_message(make_change(simulated=True)).startswith("[SIMULERAD] [LARM")


def test_json_skickas_till_webhooken(receiver):
    url, received = receiver
    notifier = WebhookNotifier(url, "json")
    notifier.notify(make_change())
    content_type, body = received.get(timeout=5)
    notifier.close()
    data = json.loads(body)
    assert content_type == "application/json"
    assert data["event"] == "raised"
    assert data["text"].startswith("[LARM KRITISK] rack-01")
    assert data["alarm"]["severity"] == "critical"


def test_ren_text_för_ntfy(receiver):
    url, received = receiver
    notifier = WebhookNotifier(url, "text")
    notifier.notify(make_change())
    content_type, body = received.get(timeout=5)
    notifier.close()
    assert content_type.startswith("text/plain")
    assert body.decode("utf-8").startswith("[LARM KRITISK]")


def test_kvittering_skickas_inte(receiver):
    url, received = receiver
    notifier = WebhookNotifier(url, "json")
    notifier.notify(make_change("acked"))
    notifier.notify(make_change("cleared"))
    _, body = received.get(timeout=5)
    notifier.close()
    assert json.loads(body)["event"] == "cleared"
    assert received.empty()


def test_mottagare_som_inte_svarar_stoppar_inte_servern(caplog):
    # Port 9 på localhost har ingen lyssnare, så anslutningen nekas.
    notifier = WebhookNotifier("http://127.0.0.1:9/hook", "json", timeout_s=1)
    notifier.notify(make_change())
    notifier._executor.shutdown(wait=True)
    assert "Kunde inte skicka avisering" in caplog.text
