"""Avisering via webhook, till exempel Teams-arbetsflöde, Slack eller ntfy.

Avisering är avstängd tills SSRMS_WEBHOOK_URL sätts. Utskicket görs i en
egen tråd så att ett långsamt eller nere mottagarsystem aldrig blockerar
mottagningen av mätvärden.
"""

from __future__ import annotations

import json
import logging
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from typing import Protocol

from .alarms import AlarmChange

log = logging.getLogger(__name__)

KIND_LABELS = {
    "raised": "LARM",
    "escalated": "ESKALERAT",
    "deescalated": "NEDGRADERAT",
    "cleared": "ÅTERSTÄLLT",
}


class Notifier(Protocol):
    def notify(self, change: AlarmChange) -> None: ...


def format_message(change: AlarmChange) -> str:
    alarm = change.alarm
    sim = "[SIMULERAD] " if alarm.simulated else ""
    kind = KIND_LABELS.get(change.kind, change.kind.upper())
    level = "" if change.kind == "cleared" else f" {alarm.severity.label_sv}"
    return f"{sim}[{kind}{level}] {alarm.node_id}: {alarm.message}"


class WebhookNotifier:
    def __init__(self, url: str, fmt: str = "json", timeout_s: float = 5.0) -> None:
        self.url = url
        self.fmt = fmt
        self.timeout_s = timeout_s
        self._executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="webhook")

    def notify(self, change: AlarmChange) -> None:
        if change.kind not in KIND_LABELS:
            return
        self._executor.submit(self._send, change)

    def _send(self, change: AlarmChange) -> None:
        text = format_message(change)
        if self.fmt == "text":
            body = text.encode("utf-8")
            headers = {"Content-Type": "text/plain; charset=utf-8"}
        else:
            body = json.dumps({"text": text, "event": change.kind, "alarm": change.alarm.to_dict()}).encode()
            headers = {"Content-Type": "application/json"}
        request = urllib.request.Request(self.url, data=body, headers=headers, method="POST")
        try:
            with urllib.request.urlopen(request, timeout=self.timeout_s) as response:
                if response.status >= 300:
                    log.warning("Webhook svarade %s", response.status)
        except Exception as exc:  # noqa: BLE001 - avisering får aldrig krascha servern
            log.warning("Kunde inte skicka avisering: %s", exc)

    def close(self) -> None:
        self._executor.shutdown(wait=False)
