"""Hjälpfunktioner som delas av testerna."""

from __future__ import annotations

import json

PASSWORD = "korrekt-hast-batteri"


class FakeClock:
    """Styrbar klocka så att tidsgränser kan testas utan att vänta."""

    def __init__(self, start: float = 1_800_000_000.0) -> None:
        self.t = start

    def __call__(self) -> float:
        return self.t

    def advance(self, seconds: float) -> None:
        self.t += seconds


class FakePublisher:
    def __init__(self) -> None:
        self.published: list[dict] = []

    def publish_thresholds(self, data: dict) -> None:
        self.published.append(data)


class RecordingNotifier:
    def __init__(self) -> None:
        self.changes = []

    def notify(self, change) -> None:
        self.changes.append(change)


def telemetry(temp: float | None = 22.0, rh: float | None = 40.0, seq: int = 1, **extra) -> bytes:
    data = {"v": 1, "temp_c": temp, "rh_pct": rh, "seq": seq, "uptime_s": seq * 10, "rssi_dbm": -60, "fw": "0.1.0"}
    data.update(extra)
    return json.dumps(data).encode()


def login(client, username: str) -> None:
    response = client.post("/api/auth/login", json={"username": username, "password": PASSWORD})
    assert response.status_code == 200, response.text
