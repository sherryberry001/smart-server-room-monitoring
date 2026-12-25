"""Scenarier för simulerade sensornoder.

Varje scenario är en funktion av tiden t (sekunder sedan start). Ett
helt förlopp tar 720 sekunder och upprepas sedan, så att en demo kan
köras hur länge som helst.

  normal     stabilt klimat med lite brus
  kylfel     kylan slutar fungera, temperaturen stiger och återhämtar sig
  torrt      luftfuktigheten sjunker under gränserna
  fuktigt    luftfuktigheten stiger över gränserna
  sensorfel  sensorn slutar svara en stund
  bortfall   noden försvinner från nätet en stund (Last Will testas)
"""

from __future__ import annotations

import json
import math
import random
from dataclasses import dataclass

SCENARIOS = ("normal", "kylfel", "torrt", "fuktigt", "sensorfel", "bortfall")
DEMO_ROTATION = ("normal", "kylfel", "bortfall", "fuktigt", "sensorfel", "torrt")
CYCLE_S = 720


@dataclass(frozen=True)
class Sample:
    temp_c: float
    rh_pct: float
    sensor_ok: bool = True
    online: bool = True


def _bump(t: float, start: float, rise_s: float, hold_s: float, fall_s: float, height: float) -> float:
    """Trapetsform: stiger, ligger kvar och sjunker tillbaka."""
    if t < start:
        return 0.0
    t -= start
    if t < rise_s:
        return height * t / rise_s
    t -= rise_s
    if t < hold_s:
        return height
    t -= hold_s
    if t < fall_s:
        return height * (1 - t / fall_s)
    return 0.0


def sample(scenario: str, t: float, rng: random.Random) -> Sample:
    if scenario not in SCENARIOS:
        raise ValueError(f"okänt scenario: {scenario}")
    phase = t % CYCLE_S
    temp = 22.5 + 0.6 * math.sin(2 * math.pi * t / 900) + rng.gauss(0, 0.08)
    rh = 42.0 + 2.5 * math.sin(2 * math.pi * t / 1200 + 1) + rng.gauss(0, 0.3)

    if scenario == "kylfel":
        # 60 s normalt, 240 s uppvärmning till cirka 34 °C, 120 s kvar, 150 s nedkylning.
        temp += _bump(phase, 60, 240, 120, 150, 12.0)
        rh -= _bump(phase, 60, 240, 120, 150, 8.0)
    elif scenario == "torrt":
        rh -= _bump(phase, 60, 200, 120, 150, 30.0)
    elif scenario == "fuktigt":
        rh += _bump(phase, 60, 200, 120, 150, 33.0)
    elif scenario == "sensorfel" and 60 <= phase < 150:
        return Sample(temp, rh, sensor_ok=False)
    elif scenario == "bortfall" and 60 <= phase < 150:
        return Sample(temp, rh, online=False)

    return Sample(round(min(max(temp, -40.0), 80.0), 2), round(min(max(rh, 0.0), 100.0), 2))


def scenario_for(index: int, scenario: str) -> str:
    """Med scenariot "demo" får varje nod ett eget scenario i tur och ordning."""
    if scenario == "demo":
        return DEMO_ROTATION[index % len(DEMO_ROTATION)]
    return scenario


def build_payload(s: Sample, seq: int, uptime_s: int, rssi_dbm: int = -55) -> bytes:
    data: dict = {"v": 1, "seq": seq, "uptime_s": uptime_s, "fw": "sim-0.1.0", "sim": True, "rssi_dbm": rssi_dbm}
    if s.sensor_ok:
        data.update(sensor_ok=True, temp_c=round(s.temp_c, 1), rh_pct=round(s.rh_pct, 1))
    else:
        data.update(sensor_ok=False, error="simulerat sensorfel")
    return json.dumps(data).encode()
