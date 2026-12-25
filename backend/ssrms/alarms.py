"""Larmmotor med hysteres.

Varje kombination av nod och mätstorhet har högst ett aktivt larm. Ett
larm kan gå upp i nivå (varning till kritisk), gå ner och till sist
återställas. Hysteresen gör att ett värde som pendlar runt en gräns inte
ger en ström av larm: för att ett larm ska gå ner en nivå måste värdet
passera gränsen med minst hysteresvärdet.

Förutom mätvärdena hanterar motorn två tillståndslarm:
  "offline"  noden har kopplats från eller slutat skicka
  "sensor"   noden rapporterar att sensorn inte går att läsa
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from typing import Any

from .domain import METRIC_NAMES, METRIC_UNITS, METRICS, MetricThresholds, Reading, Severity, Thresholds

CONDITION_METRICS = ("offline", "sensor")
CONDITION_CLEARED = {"offline": "Kontakten är återställd", "sensor": "Sensorn fungerar igen"}


@dataclass(frozen=True)
class Level:
    severity: Severity
    side: str | None = None  # "high", "low" eller None

    @property
    def ok(self) -> bool:
        return self.severity == Severity.OK


OK_LEVEL = Level(Severity.OK)


def raw_level(value: float, t: MetricThresholds) -> Level:
    """Nivå utan hänsyn till hysteres."""
    if value >= t.high_crit:
        return Level(Severity.CRITICAL, "high")
    if value >= t.high_warn:
        return Level(Severity.WARNING, "high")
    if value <= t.low_crit:
        return Level(Severity.CRITICAL, "low")
    if value <= t.low_warn:
        return Level(Severity.WARNING, "low")
    return OK_LEVEL


def classify(value: float, t: MetricThresholds, prev: Level) -> Level:
    """Nivå med hysteres utifrån föregående nivå.

    Exempel med varning vid 27 °C och hysteres 0,5: ett aktivt
    varningslarm ligger kvar tills temperaturen är under 26,5 °C.
    """
    level = raw_level(value, t)
    if prev.ok or level.severity >= prev.severity and level.side == prev.side:
        return level
    if level.side not in (None, prev.side):
        # Värdet har hoppat till andra sidan, till exempel från för varmt
        # till för kallt. Då gäller den nya nivån direkt.
        return level
    shifted = value + t.hysteresis if prev.side == "high" else value - t.hysteresis
    held = raw_level(shifted, t)
    if held.side == prev.side and held.severity > level.severity:
        return Level(min(held.severity, prev.severity), prev.side)
    return level


@dataclass
class Alarm:
    node_id: str
    metric: str
    severity: Severity
    side: str | None
    message: str
    raised_at: float
    updated_at: float
    id: int | None = None
    cleared_at: float | None = None
    acked_at: float | None = None
    acked_by: str | None = None
    peak_value: float | None = None
    simulated: bool = False
    # Högsta nivån larmet har nått. severity är nivån just nu och kan sjunka
    # från kritisk till varning innan larmet återställs.
    peak_severity: Severity | None = None

    def __post_init__(self) -> None:
        if self.peak_severity is None:
            self.peak_severity = self.severity

    @property
    def active(self) -> bool:
        return self.cleared_at is None

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "node_id": self.node_id,
            "metric": self.metric,
            "severity": self.severity.key,
            "severity_label": self.severity.label_sv,
            "peak_severity": self.peak_severity.key,
            "peak_severity_label": self.peak_severity.label_sv,
            "side": self.side,
            "message": self.message,
            "raised_at": self.raised_at,
            "updated_at": self.updated_at,
            "cleared_at": self.cleared_at,
            "acked_at": self.acked_at,
            "acked_by": self.acked_by,
            "peak_value": self.peak_value,
            "simulated": self.simulated,
            "active": self.active,
        }


@dataclass(frozen=True)
class AlarmChange:
    kind: str  # raised, escalated, deescalated, cleared, acked
    alarm: Alarm


def _fmt(value: float) -> str:
    return f"{value:.1f}".replace(".", ",")


def metric_message(metric: str, level: Level, value: float, t: MetricThresholds) -> str:
    name = METRIC_NAMES[metric]
    unit = METRIC_UNITS[metric]
    direction = "hög" if level.side == "high" else "låg"
    if level.severity == Severity.CRITICAL:
        limit = t.high_crit if level.side == "high" else t.low_crit
        return f"Kritiskt {direction} {name}: {_fmt(value)} {unit} (gräns {_fmt(limit)} {unit})"
    limit = t.high_warn if level.side == "high" else t.low_warn
    return f"{direction.capitalize()} {name}: {_fmt(value)} {unit} (varningsgräns {_fmt(limit)} {unit})"


class AlarmEngine:
    def __init__(self, thresholds: Thresholds) -> None:
        self.thresholds = thresholds
        self.active: dict[tuple[str, str], Alarm] = {}

    def load_active(self, alarms: list[Alarm]) -> None:
        """Återställer aktiva larm efter omstart så att de inte dubbleras."""
        for alarm in alarms:
            if alarm.active:
                self.active[(alarm.node_id, alarm.metric)] = alarm

    def find(self, alarm_id: int) -> Alarm | None:
        for alarm in self.active.values():
            if alarm.id == alarm_id:
                return alarm
        return None

    def active_for_node(self, node_id: str) -> list[Alarm]:
        return [a for (n, _), a in self.active.items() if n == node_id]

    def evaluate_reading(self, reading: Reading) -> list[AlarmChange]:
        changes: list[AlarmChange] = []
        now = reading.ts
        if reading.sensor_ok:
            for metric in METRICS:
                value = getattr(reading, metric)
                if value is None:
                    continue
                change = self._evaluate_metric(reading.node_id, metric, value, now, reading.simulated)
                if change:
                    changes.append(change)
        message = f"Sensorfel: {reading.error or 'sensorn går inte att läsa'}"
        change = self.set_condition(
            reading.node_id, "sensor", not reading.sensor_ok, Severity.WARNING, message, now, reading.simulated
        )
        if change:
            changes.append(change)
        return changes

    def _evaluate_metric(
        self, node_id: str, metric: str, value: float, now: float, simulated: bool
    ) -> AlarmChange | None:
        t = self.thresholds.for_metric(metric)
        key = (node_id, metric)
        current = self.active.get(key)
        prev = Level(current.severity, current.side) if current else OK_LEVEL
        level = classify(value, t, prev)

        if current and not level.ok and level.side == current.side:
            current.peak_value = _peak(current.peak_value, value, current.side)

        if level == prev:
            return None
        if current is None:
            alarm = Alarm(
                node_id=node_id,
                metric=metric,
                severity=level.severity,
                side=level.side,
                message=metric_message(metric, level, value, t),
                raised_at=now,
                updated_at=now,
                peak_value=value,
                simulated=simulated,
            )
            self.active[key] = alarm
            return AlarmChange("raised", alarm)
        if level.ok or level.side != current.side:
            cleared = self._clear(key, now, f"{METRIC_NAMES[metric].capitalize()} tillbaka inom gränserna")
            if level.ok:
                return cleared
            # Sidbyte: det gamla larmet återställs och ett nytt startas.
            alarm = Alarm(
                node_id=node_id,
                metric=metric,
                severity=level.severity,
                side=level.side,
                message=metric_message(metric, level, value, t),
                raised_at=now,
                updated_at=now,
                peak_value=value,
                simulated=simulated,
            )
            self.active[key] = alarm
            return AlarmChange("raised", alarm)
        kind = "escalated" if level.severity > current.severity else "deescalated"
        current.severity = level.severity
        current.peak_severity = max(current.peak_severity, level.severity)
        current.updated_at = now
        current.message = metric_message(metric, level, value, t)
        if kind == "escalated":
            # Ett eskalerat larm ska kvitteras igen.
            current.acked_at = None
            current.acked_by = None
        return AlarmChange(kind, current)

    def set_condition(
        self,
        node_id: str,
        metric: str,
        active: bool,
        severity: Severity,
        message: str,
        now: float,
        simulated: bool,
    ) -> AlarmChange | None:
        key = (node_id, metric)
        current = self.active.get(key)
        if active and current is None:
            alarm = Alarm(
                node_id=node_id,
                metric=metric,
                severity=severity,
                side=None,
                message=message,
                raised_at=now,
                updated_at=now,
                simulated=simulated,
            )
            self.active[key] = alarm
            return AlarmChange("raised", alarm)
        if not active and current is not None:
            return self._clear(key, now, CONDITION_CLEARED.get(metric))
        return None

    def clear_node(self, node_id: str, now: float, reason: str) -> list[AlarmChange]:
        keys = [key for key in self.active if key[0] == node_id]
        return [self._clear(key, now, reason) for key in keys]

    def _clear(self, key: tuple[str, str], now: float, message: str | None) -> AlarmChange:
        alarm = self.active.pop(key)
        cleared = replace(alarm, cleared_at=now, updated_at=now)
        if message:
            cleared.message = f"{alarm.message}. {message}"
        return AlarmChange("cleared", cleared)


def _peak(previous: float | None, value: float, side: str | None) -> float:
    if previous is None:
        return value
    return max(previous, value) if side == "high" else min(previous, value)
