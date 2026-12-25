"""Konfiguration via miljövariabler.

Alla inställningar har prefixet SSRMS_. I produktion läses de från
/etc/ssrms/ssrms.env (systemd EnvironmentFile). Under utveckling kan en
fil som heter .env i arbetskatalogen användas. Hemligheter ska aldrig
ligga i repot, bara i dessa filer.
"""

from __future__ import annotations

import os
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]


def load_env_file(path: Path, environ: dict[str, str] | None = None) -> None:
    """Läser KEY=VALUE-rader. Redan satta miljövariabler skrivs inte över."""
    environ = os.environ if environ is None else environ
    if not path.is_file():
        return
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        environ.setdefault(key, value)


def _bool(value: str | None, default: bool) -> bool:
    if value is None or value == "":
        return default
    return value.strip().lower() in {"1", "true", "yes", "ja", "on"}


def _int(value: str | None, default: int) -> int:
    if value is None or value == "":
        return default
    return int(value)


def _opt(value: str | None) -> str | None:
    return value if value else None


@dataclass(frozen=True)
class Settings:
    db_path: Path = Path("ssrms.db")
    mqtt_host: str = "localhost"
    mqtt_port: int = 1883
    mqtt_username: str | None = None
    mqtt_password: str | None = None
    mqtt_tls: bool = False
    mqtt_ca_file: str | None = None
    mqtt_client_id: str = "ssrms-backend"
    topic_root: str = "ssrms/v1"
    http_host: str = "127.0.0.1"
    http_port: int = 8080
    secret_key: str = ""
    cookie_secure: bool = False
    session_hours: int = 12
    node_timeout_s: int = 60
    retention_days: int = 30
    allow_simulated: bool = True
    webhook_url: str | None = None
    webhook_format: str = "json"
    api_docs: bool = True
    frontend_dir: Path = REPO_ROOT / "frontend"
    log_level: str = "INFO"

    @classmethod
    def from_env(cls, env: Mapping[str, str] | None = None) -> Settings:
        e = os.environ if env is None else env
        g = e.get
        settings = cls(
            db_path=Path(g("SSRMS_DB_PATH") or "ssrms.db"),
            mqtt_host=g("SSRMS_MQTT_HOST") or "localhost",
            mqtt_port=_int(g("SSRMS_MQTT_PORT"), 1883),
            mqtt_username=_opt(g("SSRMS_MQTT_USERNAME")),
            mqtt_password=_opt(g("SSRMS_MQTT_PASSWORD")),
            mqtt_tls=_bool(g("SSRMS_MQTT_TLS"), False),
            mqtt_ca_file=_opt(g("SSRMS_MQTT_CA_FILE")),
            mqtt_client_id=g("SSRMS_MQTT_CLIENT_ID") or "ssrms-backend",
            topic_root=(g("SSRMS_TOPIC_ROOT") or "ssrms/v1").strip("/"),
            http_host=g("SSRMS_HTTP_HOST") or "127.0.0.1",
            http_port=_int(g("SSRMS_HTTP_PORT"), 8080),
            secret_key=g("SSRMS_SECRET_KEY") or "",
            cookie_secure=_bool(g("SSRMS_COOKIE_SECURE"), False),
            session_hours=_int(g("SSRMS_SESSION_HOURS"), 12),
            node_timeout_s=_int(g("SSRMS_NODE_TIMEOUT_S"), 60),
            retention_days=_int(g("SSRMS_RETENTION_DAYS"), 30),
            allow_simulated=_bool(g("SSRMS_ALLOW_SIMULATED"), True),
            webhook_url=_opt(g("SSRMS_WEBHOOK_URL")),
            webhook_format=(g("SSRMS_WEBHOOK_FORMAT") or "json").lower(),
            api_docs=_bool(g("SSRMS_API_DOCS"), True),
            frontend_dir=Path(g("SSRMS_FRONTEND_DIR") or (REPO_ROOT / "frontend")),
            log_level=(g("SSRMS_LOG_LEVEL") or "INFO").upper(),
        )
        settings.validate()
        return settings

    def validate(self) -> None:
        if not 1 <= self.mqtt_port <= 65535:
            raise ValueError("SSRMS_MQTT_PORT måste vara 1-65535")
        if not 1 <= self.http_port <= 65535:
            raise ValueError("SSRMS_HTTP_PORT måste vara 1-65535")
        if self.node_timeout_s < 10:
            raise ValueError("SSRMS_NODE_TIMEOUT_S måste vara minst 10 sekunder")
        if self.retention_days < 1:
            raise ValueError("SSRMS_RETENTION_DAYS måste vara minst 1")
        if self.webhook_format not in {"json", "text"}:
            raise ValueError("SSRMS_WEBHOOK_FORMAT måste vara json eller text")
        for name, value in (("SSRMS_SECRET_KEY", self.secret_key), ("SSRMS_MQTT_PASSWORD", self.mqtt_password)):
            if value and value.startswith("byt-mig"):
                raise ValueError(f"{name} har kvar platshållaren från mallen. Byt till ett riktigt värde.")
        if self.secret_key and len(self.secret_key) < 32:
            raise ValueError("SSRMS_SECRET_KEY måste vara minst 32 tecken (skapa med python -m ssrms.cli gen-secret)")
