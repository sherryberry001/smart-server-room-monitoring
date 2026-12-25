"""Startar en riktig uvicorn-server och ansluter via HTTP och WebSocket (FR-12).

TestClient går förbi uvicorn. Det här testet tillkom när realtidskanalen
inte fungerade i en riktig körning eftersom uvicorn saknade ett
WebSocket-bibliotek (se docs/12-testprotokoll.md, avvikelse A-01).
"""

import json
import socket
import threading
import time
import urllib.request

import uvicorn
from helpers import PASSWORD, telemetry
from websockets.sync.client import connect


def free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def test_riktig_server_levererar_händelser_över_websocket(app, service):
    port = free_port()
    server = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=port, log_level="warning"))
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    try:
        deadline = time.time() + 10
        while not server.started and time.time() < deadline:
            time.sleep(0.05)
        assert server.started

        request = urllib.request.Request(
            f"http://127.0.0.1:{port}/api/auth/login",
            data=json.dumps({"username": "lasare", "password": PASSWORD}).encode(),
            headers={"Content-Type": "application/json"},
        )
        with urllib.request.urlopen(request, timeout=5) as response:
            cookie = response.headers["set-cookie"].split(";")[0]

        with connect(f"ws://127.0.0.1:{port}/api/ws", additional_headers={"Cookie": cookie}, open_timeout=5) as ws:
            service.handle_telemetry("rack-01", telemetry(24.0))
            types = []
            while "reading" not in types:
                types.append(json.loads(ws.recv(timeout=5))["type"])
    finally:
        server.should_exit = True
        thread.join(timeout=5)
