"""Domänmodell: mätvärden, gränsvärden och validering av inkommande data.

Den här modulen har inga beroenden till MQTT, databas eller webb. Det gör
den lätt att testa och lätt att förstå.
"""

from __future__ import annotations

import json
import math
import re
from dataclasses import asdict, dataclass
from enum import IntEnum
from typing import Any

METRICS = ("temp_c", "rh_pct")
METRIC_NAMES = {"temp_c": "temperatur", "rh_pct": "luftfuktighet"}
METRIC_UNITS = {"temp_c": "°C", "rh_pct": "%"}

# Tillåtna mätområden. DHT22 klarar -40 till 80 °C och 0 till 100 %RH.
VALUE_LIMITS = {"temp_c": (-40.0, 80.0), "rh_pct": (0.0, 100.0)}
MAX_HYSTERESIS = {"temp_c": 5.0, "rh_pct": 10.0}

# Konstanter i Magnus-formeln för daggpunkt, giltiga för -45 till 60 °C.
MAGNUS_A = 17.62
MAGNUS_B = 243.12

NODE_ID_RE = re.compile(r"^[a-z0-9][a-z0-9-]{1,31}$")
RESERVED_NODE_IDS = {"config"}
SIMULATED_PREFIX = "sim-"
MAX_PAYLOAD_BYTES = 1024


class Severity(IntEnum):
    OK = 0
    WARNING = 1
    CRITICAL = 2

    @property
    def key(self) -> str:
        return {0: "ok", 1: "warning", 2: "critical"}[int(self)]

    @property
    def label_sv(self) -> str:
        return {0: "OK", 1: "VARNING", 2: "KRITISK"}[int(self)]

    @classmethod
    def from_key(cls, key: str) -> Severity:
        return {"ok": cls.OK, "warning": cls.WARNING, "critical": cls.CRITICAL}[key]


class PayloadError(ValueError):
    """Inkommande meddelande kunde inte tolkas eller var ogiltigt."""


class ThresholdError(ValueError):
    """Gränsvärdena är inte logiskt ordnade eller ligger utanför tillåtet område."""


@dataclass(frozen=True)
class Reading:
    node_id: str
    ts: float
    temp_c: float | None
    rh_pct: float | None
    seq: int | None
    uptime_s: int | None
    rssi_dbm: int | None
    fw: str | None
    simulated: bool
    sensor_ok: bool
    error: str | None = None


def dew_point_c(temp_c: float | None, rh_pct: float | None) -> float | None:
    """Daggpunkten i °C enligt Magnus-formeln, eller None utan giltiga värden.

    Daggpunkten är temperaturen där luften blir mättad och vatten kondenserar.
    Ligger en yta, till exempel en kall kylbatterislang, under daggpunkten
    bildas kondens. Luftfuktighet under 1 % räknas som 1 % så att logaritmen
    går att beräkna.
    """
    if temp_c is None or rh_pct is None:
        return None
    gamma = math.log(max(rh_pct, 1.0) / 100.0) + MAGNUS_A * temp_c / (MAGNUS_B + temp_c)
    return round(MAGNUS_B * gamma / (MAGNUS_A - gamma), 1)


def validate_node_id(node_id: str) -> str:
    if not NODE_ID_RE.match(node_id) or node_id in RESERVED_NODE_IDS:
        raise PayloadError(f"ogiltigt nod-id: {node_id!r}")
    return node_id


def _number(data: dict[str, Any], key: str) -> float | None:
    value = data.get(key)
    if value is None:
        return None
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise PayloadError(f"{key} måste vara ett tal")
    value = float(value)
    if not math.isfinite(value):
        raise PayloadError(f"{key} är inte ett ändligt tal")
    low, high = VALUE_LIMITS[key]
    if not low <= value <= high:
        raise PayloadError(f"{key}={value} ligger utanför {low} till {high}")
    return round(value, 2)


def _opt_int(data: dict[str, Any], key: str, low: int, high: int) -> int | None:
    value = data.get(key)
    if value is None:
        return None
    if isinstance(value, bool) or not isinstance(value, int):
        raise PayloadError(f"{key} måste vara ett heltal")
    if not low <= value <= high:
        raise PayloadError(f"{key}={value} ligger utanför {low} till {high}")
    return value


def parse_telemetry(node_id: str, payload: bytes, received_at: float) -> Reading:
    """Tolkar och validerar ett telemetrimeddelande från en nod.

    Tidsstämpeln sätts av servern vid mottagning. Noden har ingen
    pålitlig klocka, och då blir alla tider jämförbara.
    """
    validate_node_id(node_id)
    if len(payload) > MAX_PAYLOAD_BYTES:
        raise PayloadError("meddelandet är för stort")
    try:
        data = json.loads(payload.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise PayloadError(f"ogiltig JSON: {exc}") from exc
    if not isinstance(data, dict):
        raise PayloadError("meddelandet måste vara ett JSON-objekt")
    if data.get("v", 1) != 1:
        raise PayloadError(f"okänd schemaversion: {data.get('v')!r}")

    sensor_ok = data.get("sensor_ok", True)
    sim = data.get("sim", False)
    if not isinstance(sensor_ok, bool) or not isinstance(sim, bool):
        raise PayloadError("sensor_ok och sim måste vara true eller false")

    temp = _number(data, "temp_c")
    rh = _number(data, "rh_pct")
    if sensor_ok and (temp is None or rh is None):
        raise PayloadError("temp_c och rh_pct krävs när sensor_ok är true")
    if not sensor_ok:
        temp = rh = None

    fw = data.get("fw")
    if fw is not None and (not isinstance(fw, str) or len(fw) > 32):
        raise PayloadError("fw måste vara en sträng på högst 32 tecken")
    error = data.get("error")
    if error is not None:
        error = str(error)[:64]

    return Reading(
        node_id=node_id,
        ts=received_at,
        temp_c=temp,
        rh_pct=rh,
        seq=_opt_int(data, "seq", 0, 2**31),
        uptime_s=_opt_int(data, "uptime_s", 0, 2**31),
        rssi_dbm=_opt_int(data, "rssi_dbm", -127, 0),
        fw=fw,
        # Ett nod-id som börjar på "sim-" räknas alltid som simulerat,
        # även om flaggan saknas. Då kan simulerad data aldrig se riktig ut.
        simulated=sim or node_id.startswith(SIMULATED_PREFIX),
        sensor_ok=sensor_ok,
        error=error,
    )


@dataclass(frozen=True)
class MetricThresholds:
    low_crit: float
    low_warn: float
    high_warn: float
    high_crit: float
    hysteresis: float

    def validate(self, metric: str) -> None:
        low, high = VALUE_LIMITS[metric]
        name = METRIC_NAMES[metric]
        values = (self.low_crit, self.low_warn, self.high_warn, self.high_crit)
        if any(not math.isfinite(v) for v in values + (self.hysteresis,)):
            raise ThresholdError(f"{name}: alla värden måste vara tal")
        if not all(low <= v <= high for v in values):
            raise ThresholdError(f"{name}: gränserna måste ligga mellan {low} och {high}")
        if not self.low_crit < self.low_warn < self.high_warn < self.high_crit:
            raise ThresholdError(f"{name}: ordningen måste vara kritisk låg < varning låg < varning hög < kritisk hög")
        if not 0 <= self.hysteresis <= MAX_HYSTERESIS[metric]:
            raise ThresholdError(f"{name}: hysteresen måste vara 0 till {MAX_HYSTERESIS[metric]}")


@dataclass(frozen=True)
class Thresholds:
    temp_c: MetricThresholds
    rh_pct: MetricThresholds

    @classmethod
    def default(cls) -> Thresholds:
        # Startvärden utifrån ASHRAE TC 9.9:s rekommenderade intervall för
        # serverrum (18-27 °C). Beställaren bestämmer de slutliga värdena.
        return cls(
            temp_c=MetricThresholds(15.0, 18.0, 27.0, 32.0, 0.5),
            rh_pct=MetricThresholds(15.0, 25.0, 60.0, 70.0, 2.0),
        )

    def for_metric(self, metric: str) -> MetricThresholds:
        return getattr(self, metric)

    def validate(self) -> Thresholds:
        for metric in METRICS:
            self.for_metric(metric).validate(metric)
        return self

    def to_dict(self) -> dict[str, Any]:
        return {"v": 1, "temp_c": asdict(self.temp_c), "rh_pct": asdict(self.rh_pct)}

    @classmethod
    def from_dict(cls, data: Any) -> Thresholds:
        if not isinstance(data, dict):
            raise ThresholdError("gränsvärden måste vara ett JSON-objekt")
        parts = {}
        for metric in METRICS:
            section = data.get(metric)
            if not isinstance(section, dict):
                raise ThresholdError(f"{METRIC_NAMES[metric]} saknas")
            try:
                parts[metric] = MetricThresholds(
                    **{
                        key: float(section[key])
                        for key in ("low_crit", "low_warn", "high_warn", "high_crit", "hysteresis")
                    }
                )
            except KeyError as exc:
                raise ThresholdError(f"{METRIC_NAMES[metric]}: {exc.args[0]} saknas") from exc
            except (TypeError, ValueError) as exc:
                raise ThresholdError(f"{METRIC_NAMES[metric]}: värdena måste vara tal") from exc
        return cls(**parts).validate()
