"""Webb-API och realtidskanal för dashboarden.

Alla /api-anrop utom /api/health och inloggningen kräver en giltig
session. Rollerna är läsare, drifttekniker och administratör:
  viewer    läsa allt
  operator  dessutom kvittera larm
  admin     dessutom ändra gränsvärden och ta bort noder
"""

from __future__ import annotations

import asyncio
import contextlib
import csv
import io
import logging
import secrets
from collections.abc import Awaitable, Callable, Iterator
from contextlib import asynccontextmanager
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any
from urllib.parse import urlparse

from fastapi import Depends, FastAPI, HTTPException, Query, Request, Response, WebSocket, WebSocketDisconnect
from fastapi.responses import JSONResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import __version__
from .auth import DUMMY_HASH, ROLE_LABELS, LoginThrottle, SessionSigner, has_role, verify_password
from .config import Settings
from .domain import ThresholdError, dew_point_c
from .notify import WebhookNotifier
from .service import MonitorService
from .storage import Storage

log = logging.getLogger(__name__)

COOKIE_NAME = "ssrms_session"
RANGES = {"1h": 3600, "6h": 6 * 3600, "24h": 86400, "7d": 7 * 86400, "30d": 30 * 86400}
MAX_POINTS = 360
SECURITY_HEADERS = {
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "same-origin",
    "Content-Security-Policy": (
        "default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; "
        "connect-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'"
    ),
}


class LoginBody(BaseModel):
    username: str = Field(min_length=1, max_length=64)
    password: str = Field(min_length=1, max_length=256)


@dataclass(frozen=True)
class User:
    username: str
    role: str

    def to_dict(self) -> dict[str, str]:
        return {"username": self.username, "role": self.role, "role_label": ROLE_LABELS[self.role]}


def bucket_for(span_s: int) -> int:
    """Väljer intervall så att varje graf får högst cirka 360 punkter."""
    return max(10, span_s // MAX_POINTS)


def _same_origin(origin: str | None, host: str | None) -> bool:
    if not origin:
        return True
    return bool(host) and urlparse(origin).netloc == host


async def _every(seconds: float, job: Callable[[], Any]) -> None:
    while True:
        await asyncio.sleep(seconds)
        try:
            job()
        except Exception:  # noqa: BLE001
            log.exception("Periodiskt jobb misslyckades")


def create_app(
    settings: Settings | None = None,
    *,
    storage: Storage | None = None,
    service: MonitorService | None = None,
    start_background: bool = True,
) -> FastAPI:
    settings = settings or Settings.from_env()
    secret = settings.secret_key
    if not secret:
        secret = secrets.token_urlsafe(48)
        log.warning("SSRMS_SECRET_KEY saknas. En tillfällig nyckel används och alla blir utloggade vid omstart.")
    storage = storage or Storage(settings.db_path)
    if service is None:
        notifier = WebhookNotifier(settings.webhook_url, settings.webhook_format) if settings.webhook_url else None
        service = MonitorService(settings, storage, notifier=notifier)
    signer = SessionSigner(secret, settings.session_hours * 3600)
    throttle = LoginThrottle()

    bridge = None
    if start_background:
        from .mqtt_bridge import MqttBridge

        bridge = MqttBridge(settings, service)

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        tasks: list[asyncio.Task] = []
        if bridge is not None:
            bridge.start()
            tasks.append(asyncio.create_task(_every(5, service.check_timeouts)))
            tasks.append(asyncio.create_task(_every(3600, service.purge_old_readings)))
        try:
            yield
        finally:
            for task in tasks:
                task.cancel()
            if bridge is not None:
                bridge.stop()

    app = FastAPI(
        title="Smart Server Room Monitoring System",
        version=__version__,
        lifespan=lifespan,
        docs_url="/api/docs" if settings.api_docs else None,
        openapi_url="/api/openapi.json" if settings.api_docs else None,
        redoc_url=None,
    )
    app.state.service = service
    app.state.storage = storage
    app.state.signer = signer

    @app.middleware("http")
    async def security(request: Request, call_next: Callable[[Request], Awaitable[Response]]) -> Response:
        # Skydd mot CSRF: ändrande anrop måste komma från samma ursprung.
        # Sessionskakan är dessutom SameSite=Strict.
        if request.method not in ("GET", "HEAD", "OPTIONS") and request.url.path.startswith("/api/"):
            if not _same_origin(request.headers.get("origin"), request.headers.get("host")):
                return JSONResponse({"detail": "Anropet kommer från fel ursprung"}, status_code=403)
        response = await call_next(request)
        for key, value in SECURITY_HEADERS.items():
            if key == "Content-Security-Policy" and request.url.path.startswith("/api/docs"):
                # Swagger UI hämtar skript från ett CDN och fungerar inte med
                # den strikta policyn. Sidan visar bara API-beskrivningen.
                continue
            response.headers.setdefault(key, value)
        if request.url.path.startswith("/api/"):
            response.headers.setdefault("Cache-Control", "no-store")
        return response

    def user_from_token(token: str | None) -> User | None:
        username = signer.verify(token)
        if username is None:
            return None
        row = storage.get_user(username)
        if row is None:
            return None
        return User(row["username"], row["role"])

    def current_user(request: Request) -> User:
        user = user_from_token(request.cookies.get(COOKIE_NAME))
        if user is None:
            raise HTTPException(status_code=401, detail="Inte inloggad")
        return user

    def require(role: str) -> Callable[[User], User]:
        def dependency(user: User = Depends(current_user)) -> User:
            if not has_role(user.role, role):
                raise HTTPException(status_code=403, detail="Behörighet saknas")
            return user

        return dependency

    @app.get("/api/health")
    def health() -> dict[str, Any]:
        """Öppen hälsokontroll för extern övervakning. Visar inga mätvärden."""
        db_ok = storage.ping()
        return {
            "status": "ok" if db_ok else "degraded",
            "version": __version__,
            "database": "ok" if db_ok else "error",
            "mqtt_connected": service.mqtt_connected,
        }

    @app.post("/api/auth/login")
    def login(body: LoginBody, request: Request, response: Response) -> dict[str, str]:
        client = request.client.host if request.client else "okänd"
        key = f"{body.username.lower()}|{client}"
        if throttle.blocked(key):
            raise HTTPException(status_code=429, detail="För många misslyckade försök. Vänta några minuter.")
        row = storage.get_user(body.username)
        valid = verify_password(body.password, row["password_hash"] if row else DUMMY_HASH)
        if not row or not valid:
            throttle.failure(key)
            storage.audit(body.username, "auth.failed", "")
            raise HTTPException(status_code=401, detail="Fel användarnamn eller lösenord")
        throttle.success(key)
        storage.audit(row["username"], "auth.login", "")
        response.set_cookie(
            COOKIE_NAME,
            signer.issue(row["username"]),
            max_age=signer.max_age_s,
            httponly=True,
            secure=settings.cookie_secure,
            samesite="strict",
            path="/",
        )
        return User(row["username"], row["role"]).to_dict()

    @app.post("/api/auth/logout")
    def logout(response: Response) -> dict[str, bool]:
        response.delete_cookie(COOKIE_NAME, path="/")
        return {"ok": True}

    @app.get("/api/auth/me")
    def me(user: User = Depends(current_user)) -> dict[str, str]:
        return user.to_dict()

    @app.get("/api/overview")
    def overview(user: User = Depends(current_user)) -> dict[str, Any]:
        return service.overview()

    @app.get("/api/nodes")
    def nodes(user: User = Depends(current_user)) -> list[dict[str, Any]]:
        return service.nodes()

    @app.delete("/api/nodes/{node_id}")
    def delete_node(node_id: str, user: User = Depends(require("admin"))) -> dict[str, bool]:
        try:
            removed = service.remove_node(node_id, user.username)
        except ValueError as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc
        if not removed:
            raise HTTPException(status_code=404, detail="Noden finns inte")
        return {"ok": True}

    @app.get("/api/readings")
    def readings(
        range_: str = Query("24h", alias="range"),
        node_id: str | None = Query(None, max_length=32),
        user: User = Depends(current_user),
    ) -> dict[str, Any]:
        if range_ not in RANGES:
            raise HTTPException(status_code=422, detail=f"range måste vara en av {', '.join(RANGES)}")
        span = RANGES[range_]
        end = service.clock()
        start = end - span
        bucket = bucket_for(span)
        return {
            "range": range_,
            "from": start,
            "to": end,
            "bucket_s": bucket,
            "columns": ["t", "temp_avg", "temp_max", "rh_avg", "rh_max"],
            "series": storage.query_series(start, end, bucket, node_id),
        }

    @app.get("/api/readings.csv")
    def readings_csv(
        range_: str = Query("24h", alias="range"),
        node_id: str | None = Query(None, max_length=32),
        user: User = Depends(current_user),
    ) -> StreamingResponse:
        """Alla mätvärden i perioden som CSV, ett värde per rad (ingen medelvärdesbildning).

        Tid anges i UTC enligt ISO 8601, decimaler med punkt och fält åtskilda
        med komma, så att filen går att läsa av Python, R och Excel med importguiden.
        """
        if range_ not in RANGES:
            raise HTTPException(status_code=422, detail=f"range måste vara en av {', '.join(RANGES)}")
        end = service.clock()
        start = end - RANGES[range_]

        def rows() -> Iterator[str]:
            buffer = io.StringIO()
            writer = csv.writer(buffer, lineterminator="\r\n")

            def flush() -> str:
                text = buffer.getvalue()
                buffer.seek(0)
                buffer.truncate()
                return text

            writer.writerow(["tid_utc", "nod", "simulerad", "temperatur_c", "luftfuktighet_pct", "daggpunkt_c"])
            yield flush()
            for n, (ts, node, simulated, temp, rh) in enumerate(storage.iter_readings(start, end, node_id), 1):
                stamp = datetime.fromtimestamp(ts, UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
                writer.writerow([stamp, node, "ja" if simulated else "nej", temp, rh, dew_point_c(temp, rh)])
                if n % 500 == 0:
                    yield flush()
            yield flush()

        filename = f"matvarden-{range_}" + (f"-{node_id}" if node_id else "")
        return StreamingResponse(
            rows(),
            media_type="text/csv; charset=utf-8",
            headers={"Content-Disposition": f'attachment; filename="{filename}.csv"'},
        )

    @app.get("/api/alarms")
    def alarms(
        state: str = Query("all", pattern="^(active|all)$"),
        limit: int = Query(100, ge=1, le=1000),
        user: User = Depends(current_user),
    ) -> list[dict[str, Any]]:
        if state == "active":
            return service.active_alarms()
        return [a.to_dict() for a in storage.list_alarms(limit)]

    @app.post("/api/alarms/{alarm_id}/ack")
    def ack(alarm_id: int, user: User = Depends(require("operator"))) -> dict[str, Any]:
        try:
            return service.ack_alarm(alarm_id, user.username)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail="Larmet finns inte") from exc

    @app.get("/api/thresholds")
    def get_thresholds(user: User = Depends(current_user)) -> dict[str, Any]:
        return service.thresholds.to_dict()

    @app.put("/api/thresholds")
    async def put_thresholds(request: Request, user: User = Depends(require("admin"))) -> dict[str, Any]:
        try:
            data = await request.json()
        except ValueError as exc:
            raise HTTPException(status_code=422, detail="Ogiltig JSON") from exc
        try:
            return service.set_thresholds(data, user.username).to_dict()
        except ThresholdError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

    @app.get("/api/audit")
    def audit(limit: int = Query(100, ge=1, le=1000), user: User = Depends(require("admin"))) -> list[dict[str, Any]]:
        return storage.list_audit(limit)

    @app.websocket("/api/ws")
    async def ws(websocket: WebSocket) -> None:
        user = user_from_token(websocket.cookies.get(COOKIE_NAME))
        if user is None or not _same_origin(websocket.headers.get("origin"), websocket.headers.get("host")):
            await websocket.close(code=1008)
            return
        # Prenumerera före accept så att inga händelser hinner tappas.
        queue = service.hub.subscribe()
        await websocket.accept()
        try:
            while True:
                try:
                    event = await asyncio.wait_for(queue.get(), timeout=25)
                except TimeoutError:
                    event = {"type": "ping"}
                await websocket.send_json(event)
        except (WebSocketDisconnect, RuntimeError):
            pass
        finally:
            service.hub.unsubscribe(queue)
            with contextlib.suppress(RuntimeError):
                await websocket.close()

    if settings.frontend_dir.is_dir():
        app.mount("/", StaticFiles(directory=settings.frontend_dir, html=True), name="frontend")
    else:
        log.warning("Hittar inte frontend-katalogen %s", settings.frontend_dir)

    return app
