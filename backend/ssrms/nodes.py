"""Håller koll på sensornoderna och om de lever.

En nod kan ha tre lägen:
  online   noden är ansluten och har skickat data inom tidsgränsen
  unknown  ingen data inom tidsgränsen (visas som "Okänd" i dashboarden)
  offline  brokern har skickat nodens Last Will, alltså tappade noden
           anslutningen utan att säga hej då

Två mekanismer används tillsammans. Last Will upptäcker en nod som
försvinner från nätet. Tidsgränsen upptäcker en nod som är ansluten men
har slutat skicka, till exempel om programmet har hängt sig.
"""

from __future__ import annotations

import time
from collections.abc import Callable
from dataclasses import asdict, dataclass
from enum import Enum
from typing import Any

from .domain import Reading, dew_point_c


class NodeState(str, Enum):
    ONLINE = "online"
    UNKNOWN = "unknown"
    OFFLINE = "offline"

    @property
    def label_sv(self) -> str:
        return {"online": "Online", "unknown": "Okänd", "offline": "Frånkopplad"}[self.value]


@dataclass
class NodeInfo:
    node_id: str
    simulated: bool = False
    first_seen: float | None = None
    last_seen: float | None = None
    mqtt_status: str | None = None
    status_changed_at: float | None = None
    fw: str | None = None
    rssi_dbm: int | None = None
    uptime_s: int | None = None
    last_seq: int | None = None
    seq_gaps: int = 0
    restarts: int = 0
    last_temp_c: float | None = None
    last_rh_pct: float | None = None
    sensor_ok: bool = True

    def state(self, now: float, timeout_s: float) -> NodeState:
        if self.mqtt_status == "offline":
            return NodeState.OFFLINE
        if self.last_seen is None or now - self.last_seen > timeout_s:
            return NodeState.UNKNOWN
        return NodeState.ONLINE

    def to_dict(self, now: float, timeout_s: float) -> dict[str, Any]:
        data = asdict(self)
        state = self.state(now, timeout_s)
        data["state"] = state.value
        data["state_label"] = state.label_sv
        # Gamla värden visas inte som aktuella när noden inte svarar.
        data["values_current"] = state == NodeState.ONLINE and self.sensor_ok
        data["dew_point_c"] = dew_point_c(self.last_temp_c, self.last_rh_pct)
        return data


class NodeRegistry:
    def __init__(self, timeout_s: float, clock: Callable[[], float] = time.time) -> None:
        self.timeout_s = timeout_s
        self.clock = clock
        self._nodes: dict[str, NodeInfo] = {}

    def restore(self, info: NodeInfo) -> None:
        # MQTT-status från före omstarten är inte längre giltig.
        info.mqtt_status = None
        self._nodes[info.node_id] = info

    def get(self, node_id: str) -> NodeInfo | None:
        return self._nodes.get(node_id)

    def all(self) -> list[NodeInfo]:
        return sorted(self._nodes.values(), key=lambda n: n.node_id)

    def remove(self, node_id: str) -> bool:
        return self._nodes.pop(node_id, None) is not None

    def state_of(self, node_id: str) -> NodeState:
        info = self._nodes.get(node_id)
        if info is None:
            return NodeState.UNKNOWN
        return info.state(self.clock(), self.timeout_s)

    def observe_reading(self, reading: Reading) -> NodeInfo:
        info = self._nodes.get(reading.node_id)
        if info is None:
            info = NodeInfo(node_id=reading.node_id, simulated=reading.simulated, first_seen=reading.ts)
            self._nodes[reading.node_id] = info
        info.last_seen = reading.ts
        if info.mqtt_status != "online":
            # Data från noden betyder att den är ansluten.
            info.mqtt_status = "online"
            info.status_changed_at = reading.ts
        info.fw = reading.fw or info.fw
        info.rssi_dbm = reading.rssi_dbm
        info.uptime_s = reading.uptime_s
        info.sensor_ok = reading.sensor_ok
        if reading.sensor_ok:
            info.last_temp_c = reading.temp_c
            info.last_rh_pct = reading.rh_pct
        if reading.seq is not None:
            if info.last_seq is not None:
                if reading.seq > info.last_seq + 1:
                    # Luckor i sekvensnumret betyder att meddelanden har tappats.
                    info.seq_gaps += reading.seq - info.last_seq - 1
                elif reading.seq <= info.last_seq:
                    # Sekvensen har börjat om, alltså har noden startat om.
                    info.restarts += 1
            info.last_seq = reading.seq
        return info

    def observe_status(self, node_id: str, status: str, now: float, simulated: bool) -> NodeInfo:
        info = self._nodes.get(node_id)
        if info is None:
            info = NodeInfo(node_id=node_id, simulated=simulated, first_seen=now)
            self._nodes[node_id] = info
        if info.mqtt_status != status:
            info.mqtt_status = status
            info.status_changed_at = now
        return info
