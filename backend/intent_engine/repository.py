"""SQLite persistence for intents, policy versions and the event history.

The backend had no database before this module, so it uses the standard
library's ``sqlite3`` (no new dependency). Set ``INTENT_DB_PATH`` to choose
the file; ``:memory:`` is supported for tests.
"""

from __future__ import annotations

import json
import os
import sqlite3
import threading
from contextlib import contextmanager
from typing import Any, Dict, Iterator, List, Optional, Tuple

DEFAULT_DB_PATH = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data", "intents.db")

_SCHEMA = """
CREATE TABLE IF NOT EXISTS intents (
    id TEXT PRIMARY KEY,
    batch_id TEXT NOT NULL,
    name TEXT NOT NULL,
    text TEXT NOT NULL,
    status TEXT NOT NULL,
    revision INTEGER NOT NULL DEFAULT 1,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    submitted_by TEXT,
    analysis TEXT NOT NULL,
    review TEXT,
    policy_id TEXT,
    policy_version INTEGER,
    path_computation TEXT,
    deployment TEXT,
    source TEXT,
    destination TEXT,
    application TEXT,
    category TEXT,
    priority TEXT,
    validation_status TEXT,
    feasibility TEXT,
    confidence REAL,
    fallback TEXT,
    policy_validation TEXT
);
CREATE INDEX IF NOT EXISTS idx_intents_status ON intents(status);
CREATE INDEX IF NOT EXISTS idx_intents_created ON intents(created_at);

CREATE TABLE IF NOT EXISTS policies (
    policy_id TEXT NOT NULL,
    version INTEGER NOT NULL,
    intent_id TEXT NOT NULL,
    created_at TEXT NOT NULL,
    content_hash TEXT NOT NULL,
    content TEXT NOT NULL,
    PRIMARY KEY (policy_id, version)
);
CREATE INDEX IF NOT EXISTS idx_policies_intent ON policies(intent_id);

CREATE TABLE IF NOT EXISTS intent_events (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    intent_id TEXT NOT NULL,
    ts TEXT NOT NULL,
    event TEXT NOT NULL,
    detail TEXT
);
CREATE INDEX IF NOT EXISTS idx_events_intent ON intent_events(intent_id);

CREATE TABLE IF NOT EXISTS assurance_samples (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    intent_id TEXT NOT NULL,
    t REAL NOT NULL,
    ts TEXT NOT NULL,
    status TEXT NOT NULL,
    satisfied INTEGER NOT NULL,
    path TEXT,
    checks TEXT,
    root_cause TEXT,
    trigger TEXT,
    reevaluation TEXT,
    sla TEXT
);
CREATE INDEX IF NOT EXISTS idx_samples_intent_t ON assurance_samples(intent_id, t);

CREATE TABLE IF NOT EXISTS settings (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL,
    updated_at TEXT
);
"""

_JSON_COLS = ("analysis", "review", "path_computation", "deployment", "fallback", "policy_validation")
SORTABLE = {"created_at", "updated_at", "priority", "status", "name"}


class IntentRepository:
    def __init__(self, path: Optional[str] = None):
        self.path = path or os.environ.get("INTENT_DB_PATH") or DEFAULT_DB_PATH
        self._lock = threading.RLock()
        if self.path != ":memory:":
            os.makedirs(os.path.dirname(os.path.abspath(self.path)), exist_ok=True)
        self._conn = sqlite3.connect(self.path, check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        self._conn.execute("PRAGMA foreign_keys = ON")
        with self._lock:
            self._conn.executescript(_SCHEMA)
            cols = {r[1] for r in self._conn.execute("PRAGMA table_info(intents)")}
            if "fallback" not in cols:  # databases created before fallback orders existed
                self._conn.execute("ALTER TABLE intents ADD COLUMN fallback TEXT")
            if "policy_validation" not in cols:  # databases created before route policy validation existed
                self._conn.execute("ALTER TABLE intents ADD COLUMN policy_validation TEXT")
            self._conn.commit()

    @contextmanager
    def tx(self) -> Iterator[sqlite3.Connection]:
        with self._lock:
            try:
                yield self._conn
                self._conn.commit()
            except Exception:
                self._conn.rollback()
                raise

    # ----------------------------------------------------------------- settings
    def get_setting(self, key: str) -> Optional[Any]:
        with self._lock:
            row = self._conn.execute("SELECT value FROM settings WHERE key = ?", (key,)).fetchone()
        return json.loads(row[0]) if row else None

    def set_setting(self, key: str, value: Any, updated_at: Optional[str] = None) -> None:
        with self.tx() as c:
            c.execute("INSERT INTO settings (key, value, updated_at) VALUES (?, ?, ?) "
                      "ON CONFLICT(key) DO UPDATE SET value = excluded.value, updated_at = excluded.updated_at",
                      (key, json.dumps(value), updated_at))

    # ------------------------------------------------------------------ intents
    @staticmethod
    def _row(row: sqlite3.Row) -> Dict[str, Any]:
        d = dict(row)
        for col in _JSON_COLS:
            if d.get(col):
                d[col] = json.loads(d[col])
        return d

    def insert_intent(self, rec: Dict[str, Any]) -> None:
        data = {k: (json.dumps(v) if k in _JSON_COLS and v is not None else v) for k, v in rec.items()}
        cols = ", ".join(data)
        marks = ", ".join(f":{k}" for k in data)
        with self.tx() as c:
            c.execute(f"INSERT INTO intents ({cols}) VALUES ({marks})", data)

    def update_intent(self, intent_id: str, fields: Dict[str, Any]) -> None:
        data = {k: (json.dumps(v) if k in _JSON_COLS and v is not None else v) for k, v in fields.items()}
        sets = ", ".join(f"{k} = :{k}" for k in data)
        data["_id"] = intent_id
        with self.tx() as c:
            c.execute(f"UPDATE intents SET {sets} WHERE id = :_id", data)

    def get_intent(self, intent_id: str) -> Optional[Dict[str, Any]]:
        with self._lock:
            row = self._conn.execute("SELECT * FROM intents WHERE id = ?", (intent_id,)).fetchone()
        return self._row(row) if row else None

    def intents_with_fallback(self) -> List[Dict[str, Any]]:
        with self._lock:
            rows = self._conn.execute("SELECT * FROM intents WHERE fallback IS NOT NULL").fetchall()
        return [self._row(r) for r in rows]

    def delete_intent(self, intent_id: str) -> bool:
        with self.tx() as c:
            cur = c.execute("DELETE FROM intents WHERE id = ?", (intent_id,))
            c.execute("DELETE FROM policies WHERE intent_id = ?", (intent_id,))
            return cur.rowcount > 0

    def list_intents(
        self,
        *,
        search: Optional[str] = None,
        filters: Optional[Dict[str, Optional[str]]] = None,
        sort: str = "created_at",
        descending: bool = True,
        limit: int = 50,
        offset: int = 0,
    ) -> Tuple[int, List[Dict[str, Any]]]:
        where, params = [], []
        for col, val in (filters or {}).items():
            if val:
                where.append(f"{col} = ?")
                params.append(val)
        if search:
            like = f"%{search.strip()}%"
            where.append("(text LIKE ? OR name LIKE ? OR id LIKE ? OR source LIKE ? OR destination LIKE ? "
                         "OR application LIKE ? OR category LIKE ? OR policy_id LIKE ?)")
            params.extend([like] * 8)
        clause = f"WHERE {' AND '.join(where)}" if where else ""
        sort_col = sort if sort in SORTABLE else "created_at"
        if sort_col == "priority":
            order = ("CASE priority WHEN 'CRITICAL' THEN 1 WHEN 'HIGH' THEN 2 WHEN 'MEDIUM' THEN 3 ELSE 4 END "
                     + ("ASC" if descending else "DESC") + ", created_at DESC")
        else:
            order = f"{sort_col} {'DESC' if descending else 'ASC'}, rowid DESC"
        with self._lock:
            total = self._conn.execute(f"SELECT COUNT(*) FROM intents {clause}", params).fetchone()[0]
            rows = self._conn.execute(f"SELECT * FROM intents {clause} ORDER BY {order} LIMIT ? OFFSET ?",
                                      params + [limit, offset]).fetchall()
        return total, [self._row(r) for r in rows]

    def stats(self) -> Dict[str, Any]:
        def group(col: str) -> Dict[str, int]:
            rows = self._conn.execute(f"SELECT {col}, COUNT(*) FROM intents GROUP BY {col}").fetchall()
            return {(r[0] or "NONE"): r[1] for r in rows}

        with self._lock:
            total = self._conn.execute("SELECT COUNT(*) FROM intents").fetchone()[0]
            avg_conf = self._conn.execute("SELECT AVG(confidence), COUNT(confidence) FROM intents WHERE confidence IS NOT NULL").fetchone()
            reviewed = self._conn.execute("SELECT COUNT(*) FROM intents WHERE review IS NOT NULL").fetchone()[0]
            policies = self._conn.execute("SELECT COUNT(DISTINCT policy_id), COUNT(*) FROM policies").fetchone()
            batches = self._conn.execute("SELECT COUNT(DISTINCT batch_id) FROM intents").fetchone()[0]
            last = self._conn.execute("SELECT MAX(created_at) FROM intents").fetchone()[0]
            return {
                "total_intents": total,
                "submissions": batches,
                "by_status": group("status"),
                "by_validation": group("validation_status"),
                "by_feasibility": group("feasibility"),
                "by_priority": group("priority"),
                "by_category": group("category"),
                "by_application": group("application"),
                "reviewed": reviewed,
                "policies": policies[0],
                "policy_versions": policies[1],
                "average_confidence": round(avg_conf[0], 3) if avg_conf[0] is not None else None,
                "confidence_samples": avg_conf[1],
                "last_submission_at": last,
            }

    # ----------------------------------------------------------------- policies
    def insert_policy(self, policy_id: str, version: int, intent_id: str, created_at: str, content_hash: str,
                      content: Dict[str, Any]) -> None:
        with self.tx() as c:
            c.execute("INSERT INTO policies (policy_id, version, intent_id, created_at, content_hash, content) "
                      "VALUES (?, ?, ?, ?, ?, ?)",
                      (policy_id, version, intent_id, created_at, content_hash, json.dumps(content)))

    def get_policy(self, policy_id: str, version: Optional[int] = None) -> Optional[Dict[str, Any]]:
        with self._lock:
            if version is None:
                row = self._conn.execute("SELECT content FROM policies WHERE policy_id = ? ORDER BY version DESC LIMIT 1",
                                         (policy_id,)).fetchone()
            else:
                row = self._conn.execute("SELECT content FROM policies WHERE policy_id = ? AND version = ?",
                                         (policy_id, version)).fetchone()
        return json.loads(row[0]) if row else None

    def policy_versions(self, policy_id: str) -> List[Dict[str, Any]]:
        with self._lock:
            rows = self._conn.execute("SELECT version, created_at, content_hash, content FROM policies WHERE policy_id = ? "
                                      "ORDER BY version DESC", (policy_id,)).fetchall()
        out = []
        for r in rows:
            content = json.loads(r["content"])
            out.append({
                "version": r["version"],
                "created_at": r["created_at"],
                "content_hash": r["content_hash"],
                "state": content.get("state"),
                "validation_status": (content.get("validation") or {}).get("status"),
                "path_computation_status": (content.get("sr_policy") or {}).get("path_computation_status"),
                "deployment_status": (content.get("deployment") or {}).get("status"),
                "intent_revision": content.get("intent_revision"),
            })
        return out

    def list_latest_policies(self, limit: int = 100) -> List[Dict[str, Any]]:
        with self._lock:
            rows = self._conn.execute(
                "SELECT p.content FROM policies p JOIN (SELECT policy_id, MAX(version) v FROM policies GROUP BY policy_id) m "
                "ON p.policy_id = m.policy_id AND p.version = m.v ORDER BY p.created_at DESC LIMIT ?", (limit,)).fetchall()
        return [json.loads(r[0]) for r in rows]

    # ------------------------------------------------------------------- events
    def add_event(self, intent_id: str, ts: str, event: str, detail: str = "") -> None:
        with self.tx() as c:
            c.execute("INSERT INTO intent_events (intent_id, ts, event, detail) VALUES (?, ?, ?, ?)",
                      (intent_id, ts, event, detail))

    # -------------------------------------------------------- assurance samples
    _SAMPLE_JSON = ("path", "checks", "root_cause", "reevaluation", "sla")

    def add_sample(self, intent_id: str, s: Dict[str, Any]) -> None:
        """One assurance cycle, compacted (check name/state/detail only), for SLA reports across restarts."""
        checks = [{k: c.get(k) for k in ("check", "state", "detail")} for c in s.get("checks") or []]
        sla = {k: (s.get("sla") or {}).get(k) for k in ("rtt_avg_ms", "rtt_max_ms", "loss_pct")}
        sla["p_breach"] = (s.get("sla_ml") or {}).get("p_breach")
        ev = s.get("reevaluation")
        ev = {k: ev.get(k) for k in ("trigger", "outcome", "detail")} if ev else None
        with self.tx() as c:
            c.execute("INSERT INTO assurance_samples (intent_id, t, ts, status, satisfied, path, checks, root_cause, "
                      "trigger, reevaluation, sla) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                      (intent_id, s["t"], s["ts"], s["status"], int(bool(s.get("satisfied"))),
                       json.dumps(s.get("path")), json.dumps(checks), json.dumps(s.get("root_cause")),
                       s.get("trigger"), json.dumps(ev), json.dumps(sla)))

    def samples(self, intent_id: str, since: float = 0.0, until: Optional[float] = None,
                with_prior: bool = True) -> List[Dict[str, Any]]:
        """Samples in ``[since, until]`` (oldest first); with ``with_prior`` also the last one before ``since``."""
        until = until if until is not None else float("inf")
        with self._lock:
            rows = self._conn.execute("SELECT * FROM assurance_samples WHERE intent_id = ? AND t >= ? AND t <= ? "
                                      "ORDER BY t", (intent_id, since, until)).fetchall()
            prior = self._conn.execute("SELECT * FROM assurance_samples WHERE intent_id = ? AND t < ? "
                                       "ORDER BY t DESC LIMIT 1", (intent_id, since)).fetchall() if with_prior else []
        out = []
        for r in list(prior) + list(rows):
            d = dict(r)
            for k in self._SAMPLE_JSON:
                d[k] = json.loads(d[k]) if d.get(k) else None
            d["satisfied"] = bool(d["satisfied"])
            out.append(d)
        return out

    def sampled_intents(self, since: float = 0.0) -> List[str]:
        with self._lock:
            return [r[0] for r in self._conn.execute(
                "SELECT DISTINCT intent_id FROM assurance_samples WHERE t >= ?", (since,)).fetchall()]

    def prune_samples(self, before: float) -> int:
        with self.tx() as c:
            return c.execute("DELETE FROM assurance_samples WHERE t < ?", (before,)).rowcount

    def events(self, intent_id: Optional[str] = None, limit: int = 100) -> List[Dict[str, Any]]:
        with self._lock:
            if intent_id:
                rows = self._conn.execute("SELECT * FROM intent_events WHERE intent_id = ? ORDER BY id DESC LIMIT ?",
                                          (intent_id, limit)).fetchall()
            else:
                rows = self._conn.execute("SELECT * FROM intent_events ORDER BY id DESC LIMIT ?", (limit,)).fetchall()
        return [dict(r) for r in rows]
