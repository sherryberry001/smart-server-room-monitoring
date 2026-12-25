"""Nodens huvudloop.

Loopen blockerar aldrig länge: varje varv kontrollerar den Wi-Fi, MQTT,
om det är dags att mäta, om det har kommit meddelanden och vilken färg
LED:en ska ha. Allt som rör hårdvara skickas in i konstruktorn. Det gör
att samma kod kan köras på Picon och testas på datorn med låtsasobjekt.

Beroenden som skickas in:
  led           objekt med set((r, g, b))
  sensor        objekt med read() -> (temp, rh), kastar OSError vid fel
  wifi          objekt med connected(), start_connect(), rssi()
  mqtt_factory  funktion som returnerar en MQTT-klient med samma metoder
                som umqtt.simple.MQTTClient
  clock         objekt med ticks_ms(), ticks_diff(), ticks_add(), time()
"""

from ssrms_node import __version__, logic


class NodeApp:
    def __init__(
        self,
        cfg,
        node_id,
        led,
        sensor,
        wifi,
        mqtt_factory,
        clock,
        rand=None,
        heartbeat_led=None,
        watchdog=None,
        log=print,
    ):
        self.cfg = cfg
        self.node_id = node_id
        self.led = led
        self.sensor = sensor
        self.wifi = wifi
        self.mqtt_factory = mqtt_factory
        self.clock = clock
        self.heartbeat_led = heartbeat_led
        self.watchdog = watchdog
        self._log = log

        self.topics = logic.topics(cfg.TOPIC_ROOT, node_id)
        self.thresholds = logic.DEFAULT_THRESHOLDS
        self.client = None
        self.seq = 0
        self.level = logic.OK
        self.booting = True
        self.failures = logic.FailureCounter(cfg.SENSOR_FAILURES_BEFORE_ERROR)
        self.last_temp = None
        self.last_rh = None
        self.wifi_backoff = logic.Backoff(2000, 60000, rand)
        self.mqtt_backoff = logic.Backoff(1000, 60000, rand)

        now = clock.ticks_ms()
        self.boot_time = clock.time()
        self.wifi_started = None
        self.wifi_was_connected = False
        self.next_wifi_try = now
        self.next_mqtt_try = now
        self.next_read = now
        self.last_activity = now

    def log(self, message):
        uptime = int(self.clock.time() - self.boot_time)
        self._log("[{:>6}s] {}".format(uptime, message))

    # Huvudloopen

    def run(self, sleep_ms):
        self.log("SSRMS-nod {} startar, firmware {}".format(self.node_id, __version__))
        while True:
            self.step()
            sleep_ms(50)

    def step(self):
        now = self.clock.ticks_ms()
        if self.watchdog is not None:
            self.watchdog.feed()
        self._ensure_wifi(now)
        self._ensure_mqtt(now)
        if self.clock.ticks_diff(now, self.next_read) >= 0:
            self.next_read = self.clock.ticks_add(now, self.cfg.READ_INTERVAL_S * 1000)
            self._measure_and_publish(now)
        self._poll(now)
        self._update_led(now)

    # Wi-Fi

    def _ensure_wifi(self, now):
        if self.wifi.connected():
            if not self.wifi_was_connected:
                self.log("Wi-Fi anslutet")
                self.wifi_was_connected = True
            self.wifi_started = None
            self.wifi_backoff.reset()
            return
        if self.wifi_was_connected:
            self.log("Wi-Fi tappat")
            self.wifi_was_connected = False
        if self.client is not None:
            self._drop_mqtt("Wi-Fi saknas")
        if self.wifi_started is not None:
            if self.clock.ticks_diff(now, self.wifi_started) < self.cfg.WIFI_CONNECT_TIMEOUT_S * 1000:
                return
            delay = self.wifi_backoff.next_delay_ms()
            self.log("Wi-Fi-anslutningen tog för lång tid, nytt försök om {} s".format(delay // 1000))
            self.wifi_started = None
            self.next_wifi_try = self.clock.ticks_add(now, delay)
            return
        if self.clock.ticks_diff(now, self.next_wifi_try) >= 0:
            self.log("Ansluter till Wi-Fi")
            self.wifi.start_connect()
            self.wifi_started = now

    # MQTT

    def _ensure_mqtt(self, now):
        if self.client is not None or not self.wifi.connected():
            return
        if self.clock.ticks_diff(now, self.next_mqtt_try) < 0:
            return
        client = None
        try:
            client = self.mqtt_factory(self.node_id)
            # Last Will: om noden försvinner utan att säga hej då skickar
            # brokern "offline" åt den. Servern ser då direkt att noden är borta.
            client.set_last_will(self.topics["status"], b"offline", retain=True, qos=1)
            client.set_callback(self._on_message)
            client.connect()
            # QoS 0 här. umqtt.simple väntar annars blockerande på kvittens.
            client.publish(self.topics["status"], b"online", True, 0)
            client.subscribe(self.topics["thresholds"], 1)
        except Exception as exc:  # umqtt kastar både OSError och MQTTException
            self._close_quietly(client)
            delay = self.mqtt_backoff.next_delay_ms()
            self.log("MQTT-anslutningen misslyckades ({}), nytt försök om {} s".format(exc, delay // 1000))
            self.next_mqtt_try = self.clock.ticks_add(now, delay)
            return
        self.client = client
        self.mqtt_backoff.reset()
        self.last_activity = now
        self.log("MQTT anslutet")

    def _on_message(self, topic, msg):
        if isinstance(topic, bytes):
            topic = topic.decode()
        if topic == self.topics["thresholds"]:
            new = logic.parse_thresholds(msg, self.thresholds)
            if new is self.thresholds:
                self.log("Ogiltiga gränsvärden från servern ignorerades")
                return
            self.thresholds = new
            self.level = logic.evaluate(self.last_temp, self.last_rh, self.thresholds)
            self.log("Nya gränsvärden från servern")

    def _poll(self, now):
        if self.client is None:
            return
        try:
            self.client.check_msg()
            # umqtt.simple skickar inte keepalive själv. Utan trafik inom
            # keepalive-tiden kopplar brokern bort noden.
            half_keepalive = self.cfg.MQTT_KEEPALIVE_S * 500
            if self.clock.ticks_diff(now, self.last_activity) > half_keepalive:
                self.client.ping()
                self.last_activity = now
        except Exception as exc:
            self._drop_mqtt("fel vid mottagning: {}".format(exc))

    def _publish(self, topic, payload, now):
        if self.client is None:
            return False
        if isinstance(payload, str):
            # Längden i MQTT-paketet räknas i byte, och "läsfel" innehåller å/ä/ö.
            payload = payload.encode()
        try:
            self.client.publish(topic, payload)
        except Exception as exc:
            self._drop_mqtt("publiceringen misslyckades: {}".format(exc))
            return False
        self.last_activity = now
        if self.heartbeat_led is not None:
            self.heartbeat_led.toggle()
        return True

    def _drop_mqtt(self, reason):
        self.log("MQTT nedkopplat: {}".format(reason))
        # Stäng utan DISCONNECT. Då skickar brokern Last Will "offline".
        self._close_quietly(self.client)
        self.client = None
        now = self.clock.ticks_ms()
        self.next_mqtt_try = self.clock.ticks_add(now, self.mqtt_backoff.next_delay_ms())

    @staticmethod
    def _close_quietly(client):
        if client is None:
            return
        try:
            client.sock.close()
        except Exception:
            pass

    # Mätning

    def _measure_and_publish(self, now):
        error = None
        try:
            temp, rh = self.sensor.read()
            self.failures.record(True)
            self.last_temp, self.last_rh = temp, rh
            self.level = logic.evaluate(temp, rh, self.thresholds)
        except OSError as exc:
            self.failures.record(False)
            if not self.failures.faulty:
                self.log("Sensorläsningen misslyckades ({}), försöker igen".format(exc))
                self.booting = False
                return
            # I MicroPython ligger felkoden i args[0]. 110 är ETIMEDOUT,
            # det vanligaste felet när en DHT-sensor inte svarar.
            code = exc.args[0] if exc.args else None
            error = "timeout" if code == 110 else "läsfel {}".format(code)
            self.log("Sensorfel: {}".format(error))
        self.booting = False
        self.seq += 1
        payload = logic.build_telemetry(
            seq=self.seq,
            uptime_s=self.clock.time() - self.boot_time,
            fw=__version__,
            temp=self.last_temp,
            rh=self.last_rh,
            rssi=self.wifi.rssi(),
            error=error,
        )
        self._publish(self.topics["telemetry"], payload, now)

    # LED

    def _update_led(self, now):
        pattern = logic.led_pattern(self.level, self.client is not None, not self.failures.faulty, self.booting)
        self.led.set(logic.led_color_at(pattern, now))
