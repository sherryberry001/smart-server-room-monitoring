"""Systemets kärna. Tar emot mätvärden och status, styr larm och lagring.

MonitorService vet ingenting om MQTT eller HTTP. MQTT-bryggan anropar
handle_telemetry() och handle_status(), webb-API:t läser och ändrar via
de publika metoderna. Det gör att hela flödet kan testas utan broker.
"""

from __future__ import annotations

import logging
import threading
import time
from collections import Counter
from collections.abc import Callable
from typing import Any, Protocol

from .alarms import AlarmChange, AlarmEngine
from .config import Settings
from .domain import PayloadError, Reading, Severity, ThresholdError, Thresholds, parse_telemetry, validate_node_id
from .events import EventHub
from .nodes import NodeInfo, NodeRegistry, NodeState
from .notify import Notifier
from .storage import Storage

log = logging.getLogger(__name__)

THRESHOLDS_KEY = "thresholds"


class Publisher(Protocol):
    def publish_thresholds(self, data: dict[str, Any]) -> None: ...


class MonitorService:
    def __init__(
        self,
        settings: Settings,
        storage: Storage,
        *,
        clock: Callable[[], float] = time.time,
        notifier: Notifier | None = None,
        publisher: Publisher | None = None,
    ) -> None:
        self.settings = settings
        self.storage = storage
        self.clock = clock
        self.notifier = notifier
        self.publisher = publisher
        self.hub = EventHub()
        self.stats: Counter[str] = Counter()
        self.mqtt_connected = False
        self._lock = threading.RLock()
        self._started_at = clock()
        self.thresholds = self._load_thresholds()
        self.engine = AlarmEngine(self.thresholds)
        self.engine.load_active(storage.active_alarms())
        self.registry = NodeRegistry(settings.node_timeout_s, clock)
        for info in storage.load_nodes():
            self.registry.restore(info)
        self._node_states: dict[str, NodeState] = {}
        self._room: dict[str, Any] | None = None

    def _load_thresholds(self) -> Thresholds:
        stored = self.storage.get_setting(THRESHOLDS_KEY)
        if stored is None:
            return Thresholds.default()
        try:
            return Thresholds.from_dict(stored)
        except ThresholdError as exc:
            log.error("Sparade gränsvärden är ogiltiga (%s), använder standardvärden", exc)
            return Thresholds.default()

    # Inkommande från MQTT

    def handle_telemetry(self, node_id: str, payload: bytes) -> Reading | None:
        now = self.clock()
        try:
            reading = parse_telemetry(node_id, payload, now)
        except PayloadError as exc:
            self.stats["rejected"] += 1
            log.warning("Avvisade telemetri från %s: %s", node_id, exc)
            return None

        with self._lock:
            if not self._accept_source(node_id, reading.simulated):
                return None
            info = self.registry.observe_reading(reading)
            self.storage.record(info, reading)
            changes = self.engine.evaluate_reading(reading)
            change = self._sync_node_state(node_id)
            if change:
                changes.append(change)
            self._apply_changes(changes)
            self.stats["accepted"] += 1
            self.hub.publish({"type": "reading", "node": self._node_dict(info)})
            self._publish_room_if_changed()
        return reading

    def handle_status(self, node_id: str, payload: bytes) -> None:
        try:
            validate_node_id(node_id)
            status = payload.decode("utf-8").strip().lower()
        except (PayloadError, UnicodeDecodeError) as exc:
            log.warning("Avvisade status från %s: %s", node_id, exc)
            return
        if status not in ("online", "offline"):
            log.warning("Okänd status från %s: %r", node_id, status)
            return
        simulated = node_id.startswith("sim-")
        with self._lock:
            existing = self.registry.get(node_id)
            if existing is None and status == "offline":
                # Ett kvarhängande offline-meddelande för en nod vi inte
                # känner till ska inte skapa en ny nod.
                return
            if not self._accept_source(node_id, simulated):
                return
            info = self.registry.observe_status(node_id, status, self.clock(), simulated)
            if existing is None:
                self.storage.record(info, None)
            change = self._sync_node_state(node_id)
            self._apply_changes([change] if change else [])
            self._publish_room_if_changed()

    def _accept_source(self, node_id: str, simulated: bool) -> bool:
        if simulated and not self.settings.allow_simulated:
            self.stats["rejected_simulated"] += 1
            log.warning("Simulerad data från %s avvisad (SSRMS_ALLOW_SIMULATED=false)", node_id)
            return False
        existing = self.registry.get(node_id)
        if existing is not None and existing.simulated != simulated:
            # Riktig och simulerad data får aldrig blandas på samma nod.
            self.stats["rejected_mixed"] += 1
            log.warning("Avvisade data från %s: blandning av simulerad och riktig data", node_id)
            return False
        return True

    def set_mqtt_connected(self, connected: bool) -> None:
        if connected != self.mqtt_connected:
            self.mqtt_connected = connected
            self.hub.publish({"type": "mqtt", "connected": connected})

    # Periodiska jobb

    def check_timeouts(self) -> None:
        """Körs med några sekunders mellanrum och upptäcker tysta noder."""
        with self._lock:
            changes = []
            for info in self.registry.all():
                change = self._sync_node_state(info.node_id)
                if change:
                    changes.append(change)
            self._apply_changes(changes)
            self._publish_room_if_changed()

    def purge_old_readings(self) -> int:
        cutoff = self.clock() - self.settings.retention_days * 86400
        removed = self.storage.purge_readings(cutoff)
        if removed:
            log.info("Rensade %d mätvärden äldre än %d dagar", removed, self.settings.retention_days)
        return removed

    def _sync_node_state(self, node_id: str) -> AlarmChange | None:
        info = self.registry.get(node_id)
        if info is None:
            return None
        now = self.clock()
        state = info.state(now, self.settings.node_timeout_s)
        if self._node_states.get(node_id) != state:
            self._node_states[node_id] = state
            self.hub.publish({"type": "node", "node": self._node_dict(info)})

        silent = state != NodeState.ONLINE
        if silent and now - self._started_at < self.settings.node_timeout_s and state == NodeState.UNKNOWN:
            # Direkt efter en omstart av servern har noderna inte hunnit
            # höra av sig. Vänta en tidsgräns innan offline-larm skapas.
            return None
        if state == NodeState.OFFLINE:
            message = "Noden har tappat anslutningen till servern"
        else:
            message = f"Ingen data från noden på mer än {self.settings.node_timeout_s} sekunder"
        return self.engine.set_condition(node_id, "offline", silent, Severity.WARNING, message, now, info.simulated)

    def _apply_changes(self, changes: list[AlarmChange]) -> None:
        for change in changes:
            self.storage.save_alarm(change.alarm)
            self.hub.publish({"type": "alarm", "change": change.kind, "alarm": change.alarm.to_dict()})
            if self.notifier is not None:
                self.notifier.notify(change)
            log.info("Larm %s: %s %s", change.kind, change.alarm.node_id, change.alarm.message)

    # Läsning för API:t

    def _node_dict(self, info: NodeInfo) -> dict[str, Any]:
        data = info.to_dict(self.clock(), self.settings.node_timeout_s)
        alarms = self.engine.active_for_node(info.node_id)
        level = max((a.severity for a in alarms), default=Severity.OK)
        data["level"] = level.key
        return data

    def nodes(self) -> list[dict[str, Any]]:
        with self._lock:
            return [self._node_dict(info) for info in self.registry.all()]

    def active_alarms(self) -> list[dict[str, Any]]:
        with self._lock:
            alarms = sorted(self.engine.active.values(), key=lambda a: (-a.severity, -a.raised_at))
            return [a.to_dict() for a in alarms]

    def room_status(self) -> dict[str, Any]:
        """Rummets samlade status.

        Finns det minst en riktig nod räknas bara riktiga noder, så att
        simulerad data aldrig påverkar statusen för det riktiga rummet.
        """
        with self._lock:
            infos = self.registry.all()
            real = [n for n in infos if not n.simulated]
            basis = real or infos
            ids = {n.node_id for n in basis}
            alarms = [a for a in self.engine.active.values() if a.node_id in ids]
            now = self.clock()
            online = [n for n in basis if n.state(now, self.settings.node_timeout_s) == NodeState.ONLINE]
            worst = max((a.severity for a in alarms), default=Severity.OK)
            if worst > Severity.OK:
                status, label = worst.key, worst.label_sv
            elif not online:
                status, label = "unknown", "OKÄND"
            else:
                status, label = "ok", "OK"
            return {
                "status": status,
                "label": label,
                "simulated": bool(basis) and not real,
                "nodes_total": len(basis),
                "nodes_online": len(online),
                "active_alarms": len(alarms),
            }

    def _publish_room_if_changed(self) -> None:
        room = self.room_status()
        if room != self._room:
            self._room = room
            self.hub.publish({"type": "room", "room": room})

    def overview(self) -> dict[str, Any]:
        with self._lock:
            return {
                "server_time": self.clock(),
                "mqtt_connected": self.mqtt_connected,
                "allow_simulated": self.settings.allow_simulated,
                "node_timeout_s": self.settings.node_timeout_s,
                "room": self.room_status(),
                "nodes": self.nodes(),
                "alarms": self.active_alarms(),
                "thresholds": self.thresholds.to_dict(),
            }

    # Ändringar från API:t

    def set_thresholds(self, data: Any, username: str) -> Thresholds:
        thresholds = Thresholds.from_dict(data)
        with self._lock:
            old = self.thresholds
            self.thresholds = thresholds
            self.engine.thresholds = thresholds
            self.storage.set_setting(THRESHOLDS_KEY, thresholds.to_dict(), username)
            self.storage.audit(username, "thresholds.update", _diff(old.to_dict(), thresholds.to_dict()))
            self.hub.publish({"type": "thresholds", "thresholds": thresholds.to_dict()})
        if self.publisher is not None:
            self.publisher.publish_thresholds(thresholds.to_dict())
        return thresholds

    def ack_alarm(self, alarm_id: int, username: str) -> dict[str, Any]:
        with self._lock:
            alarm = self.engine.find(alarm_id) or self.storage.get_alarm(alarm_id)
            if alarm is None:
                raise KeyError(alarm_id)
            if alarm.acked_at is None:
                alarm.acked_at = self.clock()
                alarm.acked_by = username
                self.storage.save_alarm(alarm)
                self.storage.audit(username, "alarm.ack", f"larm {alarm_id} {alarm.node_id} {alarm.metric}")
                self.hub.publish({"type": "alarm", "change": "acked", "alarm": alarm.to_dict()})
                self._publish_room_if_changed()
            return alarm.to_dict()

    def remove_node(self, node_id: str, username: str) -> bool:
        with self._lock:
            if self.registry.get(node_id) is None:
                return False
            if self.registry.state_of(node_id) == NodeState.ONLINE:
                raise ValueError("Noden skickar fortfarande data och kan inte tas bort")
            changes = self.engine.clear_node(node_id, self.clock(), "Noden togs bort")
            self._apply_changes(changes)
            self.registry.remove(node_id)
            self._node_states.pop(node_id, None)
            self.storage.delete_node(node_id)
            self.storage.audit(username, "node.remove", node_id)
            self.hub.publish({"type": "node_removed", "node_id": node_id})
            self._publish_room_if_changed()
            return True


def _diff(old: dict[str, Any], new: dict[str, Any]) -> str:
    parts = []
    for metric in ("temp_c", "rh_pct"):
        for key, value in new[metric].items():
            before = old[metric].get(key)
            if before != value:
                parts.append(f"{metric}.{key}: {before} -> {value}")
    return "; ".join(parts) or "inga ändringar"
