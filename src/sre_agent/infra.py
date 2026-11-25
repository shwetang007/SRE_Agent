"""Infra: SQLite run store (WAL+FTS5), quota tracking, OTel-lite tracing."""
from __future__ import annotations

import json
import sqlite3
import threading
import time
from pathlib import Path

import structlog

log = structlog.get_logger()

SCHEMA = """
CREATE TABLE IF NOT EXISTS runs(
  id TEXT PRIMARY KEY, created REAL, state TEXT, incident_json TEXT,
  report_json TEXT, events_json TEXT, tokens INTEGER DEFAULT 0);
CREATE TABLE IF NOT EXISTS evidence(
  run_id TEXT, ref TEXT, source TEXT, kind TEXT, query TEXT,
  sha TEXT, content TEXT, meta TEXT, PRIMARY KEY(run_id, ref));
CREATE TABLE IF NOT EXISTS cache(
  key TEXT PRIMARY KEY, value TEXT, expires REAL);
CREATE VIRTUAL TABLE IF NOT EXISTS fts USING fts5(doc, tokenize='porter');
"""


class RunStore:
    """Replayable run store + simple TTL cache."""

    def __init__(self, db_path: Path):
        db_path.parent.mkdir(parents=True, exist_ok=True)
        self._local = threading.local()
        self._path = db_path
        self._init()

    def _conn(self) -> sqlite3.Connection:
        conn = getattr(self._local, "conn", None)
        if conn is None:
            conn = sqlite3.connect(str(self._path), check_same_thread=False)
            conn.execute("PRAGMA journal_mode=WAL")
            conn.execute("PRAGMA synchronous=NORMAL")
            self._local.conn = conn
        return conn

    def _init(self):
        conn = self._conn()
        conn.executescript(SCHEMA)
        conn.commit()

    def create_run(self, run_id: str, incident: dict) -> None:
        conn = self._conn()
        conn.execute(
            "INSERT INTO runs(id,created,state,incident_json,events_json) VALUES(?,?,?,?,?)",
            (run_id, time.time(), "intake", json.dumps(incident), "[]"),
        )
        conn.commit()

    def update_run(self, run_id: str, state: str | None = None,
                   report: dict | None = None, event: dict | None = None,
                   tokens: int | None = None) -> None:
        conn = self._conn()
        row = conn.execute("SELECT events_json,tokens FROM runs WHERE id=?", (run_id,)).fetchone()
        if not row:
            return
        events = json.loads(row[0] or "[]")
        if event:
            events.append(event)
        sets, vals = [], []
        if state:
            sets.append("state=?"); vals.append(state)
        if report is not None:
            sets.append("report_json=?"); vals.append(json.dumps(report))
        sets.append("events_json=?"); vals.append(json.dumps(events))
        if tokens is not None:
            sets.append("tokens=tokens+?"); vals.append(tokens)
        vals.append(run_id)
        conn.execute(f"UPDATE runs SET {','.join(sets)} WHERE id=?", vals)
        conn.commit()

    def get_run(self, run_id: str) -> dict | None:
        conn = self._conn()
        row = conn.execute("SELECT * FROM runs WHERE id=?", (run_id,)).fetchone()
        if not row:
            return None
        keys = ["id", "created", "state", "incident_json", "report_json", "events_json", "tokens"]
        d = dict(zip(keys, row))
        d["incident"] = json.loads(d.pop("incident_json"))
        d["report"] = json.loads(d["report_json"]) if d.pop("report_json") else None
        d["events"] = json.loads(d.pop("events_json"))
        return d

    def list_runs(self, limit: int = 50) -> list[dict]:
        conn = self._conn()
        rows = conn.execute(
            "SELECT id,created,state,tokens FROM runs ORDER BY created DESC LIMIT ?", (limit,)
        ).fetchall()
        return [dict(zip(["id", "created", "state", "tokens"], r)) for r in rows]

    def save_evidence(self, run_id: str, ev: dict) -> None:
        conn = self._conn()
        conn.execute(
            "INSERT OR REPLACE INTO evidence(run_id,ref,source,kind,query,sha,content,meta)"
            " VALUES(?,?,?,?,?,?,?,?)",
            (run_id, ev["ref"], ev.get("source"), ev.get("kind"), ev.get("query"),
             ev.get("content_sha256"), ev.get("content", "")[:200000], json.dumps(ev.get("meta", {}))),
        )
        conn.commit()
        # index into FTS
        conn.execute("INSERT INTO fts(doc) VALUES(?)", (f"{ev.get('source','')} {ev.get('query','')} {ev.get('content','')[:8000]}",))
        conn.commit()

    def get_evidence(self, run_id: str) -> list[dict]:
        conn = self._conn()
        rows = conn.execute(
            "SELECT ref,source,kind,query,sha,content,meta FROM evidence WHERE run_id=?", (run_id,)
        ).fetchall()
        keys = ["ref", "source", "kind", "query", "content_sha256", "content", "meta"]
        return [{**dict(zip(keys, r)), "meta": json.loads(r[6] or "{}")} for r in rows]

    def cache_get(self, key: str) -> str | None:
        conn = self._conn()
        row = conn.execute("SELECT value,expires FROM cache WHERE key=?", (key,)).fetchone()
        if not row:
            return None
        if row[1] and row[1] < time.time():
            conn.execute("DELETE FROM cache WHERE key=?", (key,))
            conn.commit()
            return None
        return row[0]

    def cache_set(self, key: str, value: str, ttl_s: float = 86400) -> None:
        conn = self._conn()
        conn.execute(
            "INSERT OR REPLACE INTO cache(key,value,expires) VALUES(?,?,?)",
            (key, value, time.time() + ttl_s),
        )
        conn.commit()

    def fts_search(self, query: str, limit: int = 20) -> list[dict]:
        conn = self._conn()
        try:
            rows = conn.execute(
                "SELECT doc FROM fts WHERE fts MATCH ? LIMIT ?", (query, limit)
            ).fetchall()
            return [{"doc": r[0]} for r in rows]
        except sqlite3.OperationalError:
            return []

    def get_evidence_all(self) -> list[dict]:
        conn = self._conn()
        rows = conn.execute(
            "SELECT ref,source,kind,query,sha,content,meta FROM evidence"
        ).fetchall()
        keys = ["ref", "source", "kind", "query", "content_sha256", "content", "meta"]
        return [{**dict(zip(keys, r)), "meta": json.loads(r[6] or "{}")} for r in rows]


class QuotaManager:
    """Tracks LLM tokens + web fetches per provider per day."""

    def __init__(self):
        self._lock = threading.Lock()
        self._usage: dict[str, dict[str, int]] = {}

    def record_llm(self, provider: str, tokens: int) -> None:
        with self._lock:
            d = self._usage.setdefault(provider, {"tokens": 0, "requests": 0, "fetches": 0})
            d["tokens"] += tokens
            d["requests"] += 1

    def record_fetch(self, provider: str) -> None:
        with self._lock:
            d = self._usage.setdefault(provider, {"tokens": 0, "requests": 0, "fetches": 0})
            d["fetches"] += 1

    def snapshot(self) -> dict:
        with self._lock:
            return {k: dict(v) for k, v in self._usage.items()}


class Tracer:
    """OTel-lite: structured span log per step/tool/LLM call."""

    def __init__(self):
        self.spans: list[dict] = []

    def span(self, name: str, **attrs) -> dict:
        s = {"name": name, "start": time.time(), "attrs": attrs}
        self.spans.append(s)
        log.info("span.start", span=name, **attrs)
        return s

    def end(self, span: dict, **attrs) -> None:
        span["end"] = time.time()
        span["duration_ms"] = int((span["end"] - span["start"]) * 1000)
        span["attrs"].update(attrs)
        log.info("span.end", span=span["name"], duration_ms=span["duration_ms"])
