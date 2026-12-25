"""Gemensamma testfixturer.

Alla tester utom de som är märkta "integration" körs utan hårdvara och
utan MQTT-broker. Tiden styrs med FakeClock så att tidsgränser kan
testas utan att vänta.

Backendens moduler importeras inne i fixturerna. Då går det att köra
testerna för en del av systemet även om en annan del inte går att
importera, till exempel firmwaretesterna utan FastAPI.
"""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING

import pytest
from helpers import PASSWORD, FakeClock, FakePublisher, RecordingNotifier

if TYPE_CHECKING:
    from fastapi.testclient import TestClient
    from ssrms.config import Settings
    from ssrms.service import MonitorService
    from ssrms.storage import Storage


@pytest.fixture
def clock() -> FakeClock:
    return FakeClock()


@pytest.fixture
def settings() -> Settings:
    from ssrms.config import REPO_ROOT, Settings

    return Settings(
        db_path=Path(":memory:"),
        node_timeout_s=60,
        secret_key="t" * 48,
        frontend_dir=REPO_ROOT / "frontend",
    )


@pytest.fixture
def storage() -> Storage:
    from ssrms.storage import Storage

    s = Storage(":memory:")
    yield s
    s.close()


@pytest.fixture
def notifier() -> RecordingNotifier:
    return RecordingNotifier()


@pytest.fixture
def publisher() -> FakePublisher:
    return FakePublisher()


@pytest.fixture
def service(settings, storage, clock, notifier, publisher) -> MonitorService:
    from ssrms.service import MonitorService

    return MonitorService(settings, storage, clock=clock, notifier=notifier, publisher=publisher)


@pytest.fixture
def app(settings, storage, service):
    from ssrms.api import create_app
    from ssrms.auth import hash_password

    for name, role in (("admin", "admin"), ("tekniker", "operator"), ("lasare", "viewer")):
        storage.upsert_user(name, hash_password(PASSWORD), role)
    return create_app(settings, storage=storage, service=service, start_background=False)


@pytest.fixture
def client(app) -> TestClient:
    from fastapi.testclient import TestClient

    with TestClient(app) as c:
        yield c
