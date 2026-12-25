"""Inloggning: lösenordshashning, sessionstoken och skydd mot gissningsattacker.

Allt bygger på Pythons standardbibliotek så att det går att läsa och
förklara utan att känna till något ramverk.

Lösenord sparas som scrypt-hash med slumpat salt. Sessionen är en token
som innehåller användarnamn och utgångstid och som är signerad med HMAC.
Servern kan alltså kontrollera att ingen har ändrat den utan att spara
sessioner i databasen. Rollen slås upp i databasen vid varje anrop, så
en borttagen användare blir utloggad direkt.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import os
import re
import time
from collections import defaultdict, deque
from collections.abc import Callable

ROLES = {"viewer": 1, "operator": 2, "admin": 3}
ROLE_LABELS = {"viewer": "Läsare", "operator": "Drifttekniker", "admin": "Administratör"}
USERNAME_RE = re.compile(r"^[A-Za-z0-9._-]{2,32}$")
MIN_PASSWORD_LENGTH = 10

_SCRYPT_N = 2**14
_SCRYPT_R = 8
_SCRYPT_P = 1


def _b64(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def _unb64(text: str) -> bytes:
    return base64.urlsafe_b64decode(text + "=" * (-len(text) % 4))


def hash_password(password: str) -> str:
    salt = os.urandom(16)
    digest = hashlib.scrypt(password.encode("utf-8"), salt=salt, n=_SCRYPT_N, r=_SCRYPT_R, p=_SCRYPT_P, dklen=32)
    return f"scrypt${_SCRYPT_N}${_SCRYPT_R}${_SCRYPT_P}${_b64(salt)}${_b64(digest)}"


def verify_password(password: str, stored: str) -> bool:
    try:
        scheme, n, r, p, salt, expected = stored.split("$")
        if scheme != "scrypt":
            return False
        digest = hashlib.scrypt(password.encode("utf-8"), salt=_unb64(salt), n=int(n), r=int(r), p=int(p), dklen=32)
    except (ValueError, TypeError):
        return False
    return hmac.compare_digest(digest, _unb64(expected))


# Används när användaren inte finns, så att svarstiden blir densamma och
# det inte går att lista ut vilka användarnamn som finns.
DUMMY_HASH = hash_password(os.urandom(16).hex())


def validate_new_credentials(username: str, password: str, role: str) -> None:
    if not USERNAME_RE.match(username):
        raise ValueError("Användarnamnet får bara innehålla A-Z, 0-9, punkt, bindestreck och understreck (2-32 tecken)")
    if len(password) < MIN_PASSWORD_LENGTH:
        raise ValueError(f"Lösenordet måste vara minst {MIN_PASSWORD_LENGTH} tecken")
    if role not in ROLES:
        raise ValueError(f"Okänd roll: {role}")


def has_role(role: str, required: str) -> bool:
    return ROLES.get(role, 0) >= ROLES[required]


class SessionSigner:
    def __init__(self, secret: str, max_age_s: int, clock: Callable[[], float] = time.time) -> None:
        if len(secret) < 32:
            raise ValueError("Hemlig nyckel måste vara minst 32 tecken")
        self._key = secret.encode("utf-8")
        self.max_age_s = max_age_s
        self._clock = clock

    def _sign(self, payload: bytes) -> bytes:
        return hmac.new(self._key, payload, hashlib.sha256).digest()

    def issue(self, username: str) -> str:
        expires = int(self._clock() + self.max_age_s)
        payload = f"{username}|{expires}".encode()
        return f"{_b64(payload)}.{_b64(self._sign(payload))}"

    def verify(self, token: str | None) -> str | None:
        if not token or "." not in token:
            return None
        try:
            payload_b64, sig_b64 = token.split(".", 1)
            payload = _unb64(payload_b64)
            if not hmac.compare_digest(self._sign(payload), _unb64(sig_b64)):
                return None
            username, expires = payload.decode("utf-8").rsplit("|", 1)
            if int(expires) < self._clock():
                return None
        except (ValueError, UnicodeDecodeError):
            return None
        return username


class LoginThrottle:
    """Spärrar inloggning efter för många misslyckade försök i rad."""

    def __init__(self, max_failures: int = 5, window_s: float = 300, clock: Callable[[], float] = time.time) -> None:
        self.max_failures = max_failures
        self.window_s = window_s
        self._clock = clock
        self._failures: dict[str, deque[float]] = defaultdict(deque)

    def _prune(self, key: str) -> deque[float]:
        attempts = self._failures[key]
        limit = self._clock() - self.window_s
        while attempts and attempts[0] < limit:
            attempts.popleft()
        return attempts

    def blocked(self, key: str) -> bool:
        return len(self._prune(key)) >= self.max_failures

    def failure(self, key: str) -> None:
        self._prune(key).append(self._clock())

    def success(self, key: str) -> None:
        self._failures.pop(key, None)
