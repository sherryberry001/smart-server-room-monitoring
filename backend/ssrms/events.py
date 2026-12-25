"""Skickar händelser i realtid till anslutna webbläsare.

MQTT-klienten kör i en egen tråd medan webbservern kör i en asyncio-loop.
EventHub är bron mellan dem: publish() kan anropas från vilken tråd som
helst och lägger händelsen i varje prenumerants kö på rätt loop.
"""

from __future__ import annotations

import asyncio
import threading
from typing import Any


class EventHub:
    def __init__(self, max_queue: int = 500) -> None:
        self._max_queue = max_queue
        self._subs: dict[int, tuple[asyncio.AbstractEventLoop, asyncio.Queue]] = {}
        self._lock = threading.Lock()

    def subscribe(self) -> asyncio.Queue:
        """Måste anropas inifrån en körande asyncio-loop."""
        loop = asyncio.get_running_loop()
        queue: asyncio.Queue = asyncio.Queue(maxsize=self._max_queue)
        with self._lock:
            self._subs[id(queue)] = (loop, queue)
        return queue

    def unsubscribe(self, queue: asyncio.Queue) -> None:
        with self._lock:
            self._subs.pop(id(queue), None)

    @property
    def subscriber_count(self) -> int:
        with self._lock:
            return len(self._subs)

    def publish(self, event: dict[str, Any]) -> None:
        with self._lock:
            subs = list(self._subs.values())
        for loop, queue in subs:
            try:
                loop.call_soon_threadsafe(self._put, queue, event)
            except RuntimeError:
                # Loopen är stängd, prenumeranten finns inte längre.
                self.unsubscribe(queue)

    @staticmethod
    def _put(queue: asyncio.Queue, event: dict[str, Any]) -> None:
        if queue.full():
            # En långsam klient får tappa de äldsta händelserna hellre än
            # att servern fylls på minne. Klienten hämtar en ny översikt
            # när den återansluter.
            queue.get_nowait()
        queue.put_nowait(event)
