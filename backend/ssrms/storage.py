"""Lagring i SQLite.

SQLite valdes för att det är en fil, kräver ingen egen databasserver och
räcker gott för några noder som skickar var tionde sekund. Se ADR-005 i
docs/10-tekniska-designbeslut.md.

Anslutningen delas mellan MQTT-tråden och webbservern, därför skyddas
varje anrop av ett lås.
"""

from __future__ import annotations

import json
import sqlite3
import threading
import time
from collections.abc import Iterator
from pathlib import Path
from typing import Any

from .alarms import Alarm
from .domain import Reading, Severity
from .nodes import NodeInfo

SCHEMA_VERSION = 2

SCHEMA = """
CREATE TABLE IF NOT EXISTS nodes (
    node_id TEXT PRIMARY KEY,
    simulated INTEGER NOT NULL DEFAULT 0,
    first_seen REAL,
    last_seen REAL,
    fw TEXT,
    rssi_dbm INTEGER,
    uptime_s INTEGER,
    last_seq INTEGER,
    seq_gaps INTEGER NOT NULL DEFAULT 0,
    restarts INTEGER NOT NULL DEFAULT 0,
    last_temp_c REAL,
    last_rh_pct REAL,
    sensor_ok INTEGER NOT NULL DEFAULT 1
);
CREATE TABLE IF NOT EXISTS readings (
    id INTEGER PRIMARY KEY,
    node_id TEXT NOT NULL,
    ts REAL NOT NULL,
    temp_c REAL,
    rh_pct REAL,
    simulated INTEGER NOT NULL DEFAULT 0
);
CREATE INDEX IF NOT EXISTS idx_readings_node_ts ON readings (node_id, ts);
CREATE INDEX IF NOT EXISTS idx_readings_ts ON readings (ts);
CREATE TABLE IF NOT EXISTS alarms (
    id INTEGER PRIMARY KEY,
    node_id TEXT NOT NULL,
    metric TEXT NOT NULL,
    severity TEXT NOT NULL,
    side TEXT,
    message TEXT NOT NULL,
    raised_at REAL NOT NULL,
    updated_at REAL NOT NULL,
    cleared_at REAL,
    acked_at REAL,
    acked_by TEXT,
    peak_value REAL,
    simulated INTEGER NOT NULL DEFAULT 0,
    peak_severity TEXT
);
CREATE INDEX IF NOT EXISTS idx_alarms_active ON alarms (cleared_at);
CREATE TABLE IF NOT EXISTS settings (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL,
    updated_at REAL NOT NULL,
    updated_by TEXT
);
CREATE TABLE IF NOT EXISTS users (
    username TEXT PRIMARY KEY,
    password_hash TEXT NOT NULL,
    role TEXT NOT NULL CHECK (role IN ('viewer', 'operator', 'admin')),
    created_at REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS audit_log (
    id INTEGER PRIMARY KEY,
    ts REAL NOT NULL,
    username TEXT,
    action TEXT NOT NULL,
    detail TEXT
);
"""

NODE_COLUMNS = (
    "node_id",
    "simulated",
    "first_seen",
    "last_seen",
    "fw",
    "rssi_dbm",
    "uptime_s",
    "last_seq",
    "seq_gaps",
    "restarts",
    "last_temp_c",
    "last_rh_pct",
    "sensor_ok",
)


class Storage:
    def __init__(self, path: Path | str) -> None:
        self.path = str(path)
        if self.path != ":memory:":
            Path(self.path).parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.Lock()
        self._conn = sqlite3.connect(self.path, check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        with self._lock:
            if self.path != ":memory:":
                # WAL ger bättre samtidighet och tål strömavbrott bättre.
                self._conn.execute("PRAGMA journal_mode=WAL")
                self._conn.execute("PRAGMA synchronous=NORMAL")
            self._conn.executescript(SCHEMA)
            self._migrate()
            self._conn.execute(f"PRAGMA user_version={SCHEMA_VERSION}")
            self._conn.commit()

    def _migrate(self) -> None:
        """Uppdaterar en databas som skapades av en äldre version."""
        columns = {row["name"] for row in self._conn.execute("PRAGMA table_info(alarms)")}
        if "peak_severity" not in columns:
            # Version 1 sparade bara nuvarande nivå. För gamla larm är den
            # också det bästa vi vet om högsta nivån.
            self._conn.execute("ALTER TABLE alarms ADD COLUMN peak_severity TEXT")
            self._conn.execute("UPDATE alarms SET peak_severity = severity")

    def close(self) -> None:
        with self._lock:
            self._conn.close()

    def ping(self) -> bool:
        try:
            with self._lock:
                self._conn.execute("SELECT 1").fetchone()
            return True
        except sqlite3.Error:
            return False

    # Noder och mätvärden

    def record(self, info: NodeInfo, reading: Reading | None) -> None:
        """Sparar nodens senaste läge och mätvärdet i en och samma transaktion."""
        values = {col: getattr(info, col) for col in NODE_COLUMNS}
        values["simulated"] = int(info.simulated)
        values["sensor_ok"] = int(info.sensor_ok)
        cols = ", ".join(NODE_COLUMNS)
        params = ", ".join(f":{c}" for c in NODE_COLUMNS)
        updates = ", ".join(f"{c}=excluded.{c}" for c in NODE_COLUMNS if c != "node_id")
        with self._lock, self._conn:
            self._conn.execute(
                f"INSERT INTO nodes ({cols}) VALUES ({params}) ON CONFLICT(node_id) DO UPDATE SET {updates}",
                values,
            )
            if reading is not None and reading.sensor_ok:
                self._conn.execute(
                    "INSERT INTO readings (node_id, ts, temp_c, rh_pct, simulated) VALUES (?, ?, ?, ?, ?)",
                    (reading.node_id, reading.ts, reading.temp_c, reading.rh_pct, int(reading.simulated)),
                )

    def load_nodes(self) -> list[NodeInfo]:
        with self._lock:
            rows = self._conn.execute("SELECT * FROM nodes ORDER BY node_id").fetchall()
        nodes = []
        for row in rows:
            data = dict(row)
            data["simulated"] = bool(data["simulated"])
            data["sensor_ok"] = bool(data["sensor_ok"])
            nodes.append(NodeInfo(**data))
        return nodes

    def delete_node(self, node_id: str) -> None:
        with self._lock, self._conn:
            self._conn.execute("DELETE FROM nodes WHERE node_id = ?", (node_id,))

    def query_series(
        self, start: float, end: float, bucket_s: int, node_id: str | None = None
    ) -> dict[str, list[list[float | None]]]:
        """Medel- och maxvärden per tidsintervall, grupperat per nod.

        Varje punkt är [t, temp_medel, temp_max, rh_medel, rh_max].
        """
        sql = (
            "SELECT node_id, CAST(ts / :b AS INTEGER) * :b AS t, "
            "AVG(temp_c), MAX(temp_c), AVG(rh_pct), MAX(rh_pct) "
            "FROM readings WHERE ts >= :start AND ts <= :end"
        )
        params: dict[str, Any] = {"b": bucket_s, "start": start, "end": end}
        if node_id:
            sql += " AND node_id = :node"
            params["node"] = node_id
        sql += " GROUP BY node_id, t ORDER BY node_id, t"
        with self._lock:
            rows = self._conn.execute(sql, params).fetchall()
        series: dict[str, list[list[float | None]]] = {}
        for row in rows:
            point = [float(row[1])] + [None if v is None else round(v, 2) for v in tuple(row)[2:]]
            series.setdefault(row[0], []).append(point)
        return series

    def iter_readings(
        self, start: float, end: float, node_id: str | None = None, chunk: int = 2000
    ) -> Iterator[tuple[float, str, bool, float | None, float | None]]:
        """Alla mätvärden i perioden i tidsordning, för export.

        Läser i omgångar och släpper databaslåset mellan dem, så att en stor
        export inte stoppar mottagningen av nya mätvärden.
        """
        # (ts, id) > (start, -1) betyder alla rader från och med start.
        last_ts, last_id = start, -1
        while True:
            sql = (
                "SELECT id, ts, node_id, simulated, temp_c, rh_pct FROM readings "
                "WHERE ts <= :end AND (ts > :ts OR (ts = :ts AND id > :id))"
            )
            params: dict[str, Any] = {"end": end, "ts": last_ts, "id": last_id, "n": chunk}
            if node_id:
                sql += " AND node_id = :node"
                params["node"] = node_id
            sql += " ORDER BY ts, id LIMIT :n"
            with self._lock:
                rows = self._conn.execute(sql, params).fetchall()
            for row in rows:
                yield row["ts"], row["node_id"], bool(row["simulated"]), row["temp_c"], row["rh_pct"]
            if len(rows) < chunk:
                return
            last_id, last_ts = rows[-1]["id"], rows[-1]["ts"]

    def count_readings(self) -> int:
        with self._lock:
            return int(self._conn.execute("SELECT COUNT(*) FROM readings").fetchone()[0])

    def purge_readings(self, before_ts: float) -> int:
        with self._lock, self._conn:
            cur = self._conn.execute("DELETE FROM readings WHERE ts < ?", (before_ts,))
            return cur.rowcount

    # Larm

    def save_alarm(self, alarm: Alarm) -> Alarm:
        values = (
            alarm.node_id,
            alarm.metric,
            alarm.severity.key,
            alarm.side,
            alarm.message,
            alarm.raised_at,
            alarm.updated_at,
            alarm.cleared_at,
            alarm.acked_at,
            alarm.acked_by,
            alarm.peak_value,
            int(alarm.simulated),
            alarm.peak_severity.key,
        )
        with self._lock, self._conn:
            if alarm.id is None:
                cur = self._conn.execute(
                    "INSERT INTO alarms (node_id, metric, severity, side, message, raised_at, updated_at, "
                    "cleared_at, acked_at, acked_by, peak_value, simulated, peak_severity) "
                    "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                    values,
                )
                alarm.id = cur.lastrowid
            else:
                self._conn.execute(
                    "UPDATE alarms SET node_id=?, metric=?, severity=?, side=?, message=?, raised_at=?, "
                    "updated_at=?, cleared_at=?, acked_at=?, acked_by=?, peak_value=?, simulated=?, "
                    "peak_severity=? WHERE id=?",
                    values + (alarm.id,),
                )
        return alarm

    @staticmethod
    def _alarm(row: sqlite3.Row) -> Alarm:
        data = dict(row)
        data["severity"] = Severity.from_key(data["severity"])
        data["peak_severity"] = Severity.from_key(data["peak_severity"] or data["severity"].key)
        data["simulated"] = bool(data["simulated"])
        return Alarm(**data)

    def get_alarm(self, alarm_id: int) -> Alarm | None:
        with self._lock:
            row = self._conn.execute("SELECT * FROM alarms WHERE id = ?", (alarm_id,)).fetchone()
        return self._alarm(row) if row else None

    def active_alarms(self) -> list[Alarm]:
        with self._lock:
            rows = self._conn.execute(
                "SELECT * FROM alarms WHERE cleared_at IS NULL ORDER BY raised_at DESC"
            ).fetchall()
        return [self._alarm(r) for r in rows]

    def list_alarms(self, limit: int = 100, node_id: str | None = None) -> list[Alarm]:
        sql = "SELECT * FROM alarms"
        params: list[Any] = []
        if node_id:
            sql += " WHERE node_id = ?"
            params.append(node_id)
        sql += " ORDER BY raised_at DESC, id DESC LIMIT ?"
        params.append(limit)
        with self._lock:
            rows = self._conn.execute(sql, params).fetchall()
        return [self._alarm(r) for r in rows]

    # Inställningar

    def get_setting(self, key: str) -> Any | None:
        with self._lock:
            row = self._conn.execute("SELECT value FROM settings WHERE key = ?", (key,)).fetchone()
        return json.loads(row[0]) if row else None

    def set_setting(self, key: str, value: Any, username: str | None) -> None:
        with self._lock, self._conn:
            self._conn.execute(
                "INSERT INTO settings (key, value, updated_at, updated_by) VALUES (?, ?, ?, ?) "
                "ON CONFLICT(key) DO UPDATE SET value=excluded.value, updated_at=excluded.updated_at, "
                "updated_by=excluded.updated_by",
                (key, json.dumps(value), time.time(), username),
            )

    # Användare

    def upsert_user(self, username: str, password_hash: str, role: str) -> None:
        with self._lock, self._conn:
            self._conn.execute(
                "INSERT INTO users (username, password_hash, role, created_at) VALUES (?, ?, ?, ?) "
                "ON CONFLICT(username) DO UPDATE SET password_hash=excluded.password_hash, role=excluded.role",
                (username, password_hash, role, time.time()),
            )

    def get_user(self, username: str) -> dict[str, Any] | None:
        with self._lock:
            row = self._conn.execute("SELECT * FROM users WHERE username = ?", (username,)).fetchone()
        return dict(row) if row else None

    def list_users(self) -> list[dict[str, Any]]:
        with self._lock:
            rows = self._conn.execute("SELECT username, role, created_at FROM users ORDER BY username").fetchall()
        return [dict(r) for r in rows]

    def delete_user(self, username: str) -> bool:
        with self._lock, self._conn:
            return self._conn.execute("DELETE FROM users WHERE username = ?", (username,)).rowcount > 0

    # Granskningslogg

    def audit(self, username: str | None, action: str, detail: str = "") -> None:
        with self._lock, self._conn:
            self._conn.execute(
                "INSERT INTO audit_log (ts, username, action, detail) VALUES (?, ?, ?, ?)",
                (time.time(), username, action, detail),
            )

    def list_audit(self, limit: int = 100) -> list[dict[str, Any]]:
        with self._lock:
            rows = self._conn.execute(
                "SELECT ts, username, action, detail FROM audit_log ORDER BY id DESC LIMIT ?", (limit,)
            ).fetchall()
        return [dict(r) for r in rows]
