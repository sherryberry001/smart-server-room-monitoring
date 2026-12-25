"""Ren logik för noden: nivåer, LED-mönster, återförsök och meddelanden.

Modulen använder bara sådant som finns i både MicroPython och vanlig
Python. Därför kan den testas med pytest på datorn (tests/firmware/).
Inga typannoteringar, eftersom MicroPython saknar modulen typing.
"""

import json

OK = 0
WARNING = 1
CRITICAL = 2

DEFAULT_THRESHOLDS = {
    "temp_c": {"low_crit": 15.0, "low_warn": 18.0, "high_warn": 27.0, "high_crit": 32.0},
    "rh_pct": {"low_crit": 15.0, "low_warn": 25.0, "high_warn": 60.0, "high_crit": 70.0},
}
_KEYS = ("low_crit", "low_warn", "high_warn", "high_crit")

# Färger som (röd, grön, blå), 0-255
OFF = (0, 0, 0)
GREEN = (0, 255, 0)
YELLOW = (255, 140, 0)
RED = (255, 0, 0)
MAGENTA = (255, 0, 255)
BLUE = (0, 0, 255)

BLINK_MS = 500


def topics(root, node_id):
    base = root + "/" + node_id
    return {
        "telemetry": base + "/telemetry",
        "status": base + "/status",
        "thresholds": root + "/config/thresholds",
    }


def parse_thresholds(raw, current):
    """Tolkar gränsvärden från servern. Vid fel behålls nuvarande värden."""
    try:
        data = json.loads(raw)
        result = {}
        for metric in ("temp_c", "rh_pct"):
            section = data[metric]
            values = [float(section[k]) for k in _KEYS]
            if not (values[0] < values[1] < values[2] < values[3]):
                return current
            result[metric] = dict(zip(_KEYS, values))
        return result
    except (ValueError, KeyError, TypeError):
        return current


def level_for(value, t):
    if value is None:
        return OK
    if value >= t["high_crit"] or value <= t["low_crit"]:
        return CRITICAL
    if value >= t["high_warn"] or value <= t["low_warn"]:
        return WARNING
    return OK


def evaluate(temp, rh, thresholds):
    """Den sämsta nivån av temperatur och luftfuktighet.

    Noden utvärderar själv så att LED:en visar rätt även när servern är
    nere. Servern gör sin egen bedömning med hysteres för larmen.
    """
    return max(level_for(temp, thresholds["temp_c"]), level_for(rh, thresholds["rh_pct"]))


def led_pattern(level, connected, sensor_ok, booting=False):
    """Returnerar (färg, blink_ms). blink_ms 0 betyder fast sken.

    Färgen visar klimatet: grönt OK, gult varning, rött kritiskt, lila
    sensorfel. Blinkning betyder att noden saknar kontakt med servern och
    bara bedömer lokalt. Blått under uppstart.
    """
    if booting:
        return BLUE, 0
    if not sensor_ok:
        color = MAGENTA
    else:
        color = (GREEN, YELLOW, RED)[level]
    return color, (0 if connected else BLINK_MS)


def led_color_at(pattern, now_ms):
    color, blink_ms = pattern
    if blink_ms == 0:
        return color
    return color if (now_ms // blink_ms) % 2 == 0 else OFF


class Backoff:
    """Exponentiellt växande väntetid mellan återförsök, med spridning.

    1 s, 2 s, 4 s ... upp till max. Spridningen (jitter) gör att flera
    noder inte försöker ansluta exakt samtidigt efter ett strömavbrott.
    """

    def __init__(self, base_ms=1000, max_ms=60000, rand=None):
        self.base_ms = base_ms
        self.max_ms = max_ms
        self.attempt = 0
        self._rand = rand

    def next_delay_ms(self):
        delay = min(self.max_ms, self.base_ms * (2 ** min(self.attempt, 16)))
        self.attempt += 1
        if self._rand is not None and delay >= 4:
            delay -= self._rand(delay // 4)
        return delay

    def reset(self):
        self.attempt = 0


class FailureCounter:
    """Räknar misslyckade sensorläsningar i rad.

    Ett enstaka läsfel är vanligt för DHT-sensorer och ska inte larma.
    Först efter flera fel i rad rapporteras sensorn som trasig.
    """

    def __init__(self, threshold=3):
        self.threshold = threshold
        self.count = 0

    def record(self, ok):
        self.count = 0 if ok else self.count + 1
        return self.faulty

    @property
    def faulty(self):
        return self.count >= self.threshold


def build_telemetry(seq, uptime_s, fw, temp=None, rh=None, rssi=None, error=None, sim=False):
    data = {"v": 1, "seq": seq, "uptime_s": int(uptime_s), "fw": fw, "sim": sim}
    if rssi is not None:
        data["rssi_dbm"] = max(-127, min(0, int(rssi)))
    if error is None:
        data["sensor_ok"] = True
        data["temp_c"] = round(temp, 1)
        data["rh_pct"] = round(rh, 1)
    else:
        data["sensor_ok"] = False
        data["error"] = str(error)[:64]
    return json.dumps(data)
