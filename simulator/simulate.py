"""Simulerar en eller flera SSRMS-noder via MQTT.

All data märks som simulerad: nod-id börjar på "sim-" och varje
meddelande har "sim": true. Servern visar dem med etiketten SIMULERAD
och kan spärra dem helt med SSRMS_ALLOW_SIMULATED=false.

Exempel:
  python simulator/simulate.py --nodes 3 --scenario demo
  python simulator/simulate.py --scenario kylfel --interval 2
  SSRMS_SIM_PASSWORD=... python simulator/simulate.py --host 192.168.1.50 --nodes 2
"""

from __future__ import annotations

import argparse
import os
import random
import secrets
import signal
import sys
import time
from dataclasses import dataclass, field
from pathlib import Path

import paho.mqtt.client as mqtt

sys.path.insert(0, str(Path(__file__).resolve().parent))
from scenarios import SCENARIOS, Sample, build_payload, sample, scenario_for  # noqa: E402


def client_id_for(node_id: str) -> str:
    """Unikt klient-id per anslutning.

    Brokern kopplar bort en klient när en annan ansluter med samma id. Om
    simulatorn använde bara nod-id:t skulle två simulatorer, eller ett
    test och en simulator som redan kör, sparka ut varandra och utlösa
    varandras Last Will. Behörigheten styrs av användarnamnet, inte av id:t.
    """
    return f"{node_id}-{secrets.token_hex(3)}"


@dataclass
class SimNode:
    node_id: str
    scenario: str
    args: argparse.Namespace
    client: mqtt.Client | None = None
    seq: int = 0
    started: float = field(default_factory=time.time)

    @property
    def root(self) -> str:
        return f"{self.args.topic_root}/{self.node_id}"

    def connect(self) -> None:
        client = mqtt.Client(
            mqtt.CallbackAPIVersion.VERSION2, client_id=client_id_for(self.node_id), protocol=mqtt.MQTTv311
        )
        if self.args.password:
            # Varje simulerad nod loggar in som sitt eget nod-id, precis som
            # en riktig nod. Då fungerar brokerns ACL även för simulatorn.
            client.username_pw_set(self.args.username or self.node_id, self.args.password)
        if self.args.tls:
            client.tls_set(ca_certs=self.args.ca_file)
        client.will_set(f"{self.root}/status", "offline", qos=1, retain=True)
        client.connect(self.args.host, self.args.port, keepalive=30)
        client.loop_start()
        client.publish(f"{self.root}/status", "online", qos=1, retain=True)
        self.client = client

    def drop_abruptly(self) -> None:
        """Stänger nätverksanslutningen utan DISCONNECT, som ett strömavbrott.

        Brokern publicerar då nodens Last Will ("offline").
        """
        if self.client is None:
            return
        self.client.loop_stop()
        sock = self.client.socket()
        if sock is not None:
            sock.close()
        self.client = None

    def stop(self) -> None:
        if self.client is not None:
            self.client.publish(f"{self.root}/status", "offline", qos=1, retain=True).wait_for_publish(2)
            self.client.disconnect()
            self.client.loop_stop()
            self.client = None

    def tick(self, rng: random.Random) -> Sample:
        t = time.time() - self.started
        s = sample(self.scenario, t, rng)
        if not s.online:
            self.drop_abruptly()
            return s
        if self.client is None:
            self.connect()
        self.seq += 1
        payload = build_payload(s, self.seq, int(t), rssi_dbm=-50 - rng.randint(0, 15))
        self.client.publish(f"{self.root}/telemetry", payload, qos=0)
        return s


def describe(node: SimNode, s: Sample) -> str:
    if not s.online:
        return f"{node.node_id:<8} {node.scenario:<10} bortkopplad (Last Will)"
    if not s.sensor_ok:
        return f"{node.node_id:<8} {node.scenario:<10} sensorfel"
    temp = f"{s.temp_c:5.1f}".replace(".", ",")
    rh = f"{s.rh_pct:5.1f}".replace(".", ",")
    return f"{node.node_id:<8} {node.scenario:<10} {temp} °C {rh} %"


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Simulerade SSRMS-noder (data märks som SIMULERAD)")
    p.add_argument("--host", default=os.environ.get("SSRMS_MQTT_HOST", "localhost"))
    p.add_argument("--port", type=int, default=int(os.environ.get("SSRMS_MQTT_PORT", "1883")))
    p.add_argument("--username", default=None, help="standard: nodens eget id")
    p.add_argument("--password", default=os.environ.get("SSRMS_SIM_PASSWORD"), help="eller SSRMS_SIM_PASSWORD")
    p.add_argument("--tls", action="store_true")
    p.add_argument("--ca-file", default=None)
    p.add_argument("--topic-root", default="ssrms/v1")
    p.add_argument("--nodes", type=int, default=3)
    p.add_argument("--scenario", choices=SCENARIOS + ("demo",), default="demo")
    p.add_argument("--interval", type=float, default=5.0, help="sekunder mellan mätvärden")
    p.add_argument("--duration", type=float, default=0, help="sekunder, 0 = tills Ctrl+C")
    p.add_argument("--seed", type=int, default=None, help="för upprepbara körningar")
    args = p.parse_args(argv)
    if not 1 <= args.nodes <= 20:
        p.error("--nodes måste vara 1-20")
    if args.interval < 1:
        p.error("--interval måste vara minst 1 sekund")
    return args


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    rng = random.Random(args.seed)
    nodes = [SimNode(f"sim-{i + 1:02d}", scenario_for(i, args.scenario), args) for i in range(args.nodes)]
    running = True

    def stop(*_):
        nonlocal running
        running = False

    signal.signal(signal.SIGINT, stop)
    signal.signal(signal.SIGTERM, stop)
    print(f"SIMULATOR: {len(nodes)} noder mot {args.host}:{args.port}, intervall {args.interval} s. Ctrl+C avslutar.")
    end = time.time() + args.duration if args.duration else None
    try:
        while running and (end is None or time.time() < end):
            for node in nodes:
                try:
                    print(describe(node, node.tick(rng)))
                except OSError as exc:
                    print(f"{node.node_id:<8} kunde inte ansluta: {exc}")
                    node.client = None
            time.sleep(args.interval)
    finally:
        for node in nodes:
            node.stop()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
