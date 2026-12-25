"""Hårdvara på Picon: RGB-LED, DHT-sensor, Wi-Fi och klocka.

Den här modulen fungerar bara i MicroPython. Den testas på riktig
hårdvara enligt docs/11-testplan.md, inte i CI.
"""

import random
import time

import dht
import machine
import network


class RgbLed:
    """RGB-LED via PWM. Standard är gemensam katod (gemensamt ben till GND)."""

    def __init__(self, pins, common_anode=False, brightness=0.3, freq=1000):
        self._pwms = []
        for pin in pins:
            pwm = machine.PWM(machine.Pin(pin))
            pwm.freq(freq)
            self._pwms.append(pwm)
        self._anode = common_anode
        self._brightness = brightness
        self._current = None
        self.set((0, 0, 0))

    def set(self, color):
        if color == self._current:
            return
        self._current = color
        for pwm, value in zip(self._pwms, color):
            duty = int(value * self._brightness * 65535 // 255)
            if self._anode:
                duty = 65535 - duty
            pwm.duty_u16(duty)


class ClimateSensor:
    """DHT22 eller DHT11. DHT22 rekommenderas, se ADR-012."""

    def __init__(self, pin, kind="DHT22"):
        pin_obj = machine.Pin(pin, machine.Pin.IN, machine.Pin.PULL_UP)
        self._dev = dht.DHT22(pin_obj) if kind == "DHT22" else dht.DHT11(pin_obj)

    def read(self):
        """Returnerar (temperatur °C, luftfuktighet %). Kastar OSError vid fel."""
        self._dev.measure()
        return float(self._dev.temperature()), float(self._dev.humidity())


class Wifi:
    def __init__(self, ssid, password, hostname=None, country="SE"):
        import rp2

        rp2.country(country)
        if hostname:
            try:
                network.hostname(hostname)
            except (AttributeError, ValueError):
                pass
        self._ssid = ssid
        self._password = password
        self.wlan = network.WLAN(network.STA_IF)
        self.wlan.active(True)
        try:
            # Stänger av energisparläget i Wi-Fi-chipet. Det ger stabilare
            # anslutning på bekostnad av lite högre strömförbrukning.
            self.wlan.config(pm=0xA11140)
        except (ValueError, TypeError):
            pass

    def connected(self):
        return self.wlan.isconnected()

    def start_connect(self):
        try:
            self.wlan.disconnect()
        except OSError:
            pass
        self.wlan.connect(self._ssid, self._password)

    def rssi(self):
        try:
            return self.wlan.status("rssi")
        except (ValueError, OSError):
            return None

    def ip(self):
        return self.wlan.ifconfig()[0] if self.connected() else None


class MicroClock:
    """Klockfunktionerna i MicroPython samlade i ett objekt."""

    ticks_ms = staticmethod(time.ticks_ms)
    ticks_diff = staticmethod(time.ticks_diff)
    ticks_add = staticmethod(time.ticks_add)
    time = staticmethod(time.time)


def rand_below(n):
    return random.getrandbits(16) % n if n > 0 else 0
