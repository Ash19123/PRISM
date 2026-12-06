"""SQLite persistence: pipeline runs, stage records, live events and result documents.

Documents (analysis, candidates, validation evidence, certificates...) are stored as
JSON bodies keyed by (run_id, kind, key) so every result shown in the UI is traceable
to a persisted execution record.
"""
from __future__ import annotations

import json
import sqlite3
import threading
import time
from contextlib import contextmanager
from typing import Any, Iterator

from .config import settings

_lock = threading.RLock()

SCHEMA = """
CREATE TABLE IF NOT EXISTS runs (
    id TEXT PRIMARY KEY, repo TEXT NOT NULL, sha TEXT NOT NULL, status TEXT NOT NULL,
    started_at REAL NOT NULL, ended_at REAL, config TEXT, summary TEXT
);
CREATE TABLE IF NOT EXISTS stages (
    run_id TEXT NOT NULL, num INTEGER NOT NULL, key TEXT NOT NULL, name TEXT NOT NULL,
    status TEXT NOT NULL, started_at REAL, ended_at REAL, duration_s REAL,
    summary TEXT, error TEXT, PRIMARY KEY (run_id, num)
);
CREATE TABLE IF NOT EXISTS events (
    id INTEGER PRIMARY KEY AUTOINCREMENT, run_id TEXT NOT NULL, ts REAL NOT NULL,
    stage_num INTEGER, level TEXT NOT NULL, message TEXT NOT NULL, data TEXT
);
CREATE INDEX IF NOT EXISTS idx_events_run ON events(run_id, id);
CREATE TABLE IF NOT EXISTS docs (
    run_id TEXT NOT NULL, kind TEXT NOT NULL, key TEXT NOT NULL, body TEXT NOT NULL,
    updated_at REAL NOT NULL, PRIMARY KEY (run_id, kind, key)
);
"""


def _connect() -> sqlite3.Connection:
    settings.data_dir.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(settings.db_path, timeout=30, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    return conn


def init_db() -> None:
    with db() as conn:
        conn.executescript(SCHEMA)


@contextmanager
def db() -> Iterator[sqlite3.Connection]:
    with _lock:
        conn = _connect()
        try:
            yield conn
            conn.commit()
        finally:
            conn.close()


def _dump(obj: Any) -> str:
    return json.dumps(obj, default=str, ensure_ascii=False)


def _load(text: str | None) -> Any:
    return json.loads(text) if text else None


# --- runs -------------------------------------------------------------------
def create_run(run_id: str, repo: str, sha: str, config: dict | None = None) -> None:
    with db() as c:
        c.execute("INSERT INTO runs(id, repo, sha, status, started_at, config) VALUES (?,?,?,?,?,?)",
                  (run_id, repo, sha, "running", time.time(), _dump(config or {})))


def update_run(run_id: str, **fields: Any) -> None:
    if "summary" in fields:
        fields["summary"] = _dump(fields["summary"])
    cols = ", ".join(f"{k}=?" for k in fields)
    with db() as c:
        c.execute(f"UPDATE runs SET {cols} WHERE id=?", (*fields.values(), run_id))


def _run_row(r: sqlite3.Row) -> dict:
    d = dict(r)
    d["config"] = _load(d.get("config"))
    d["summary"] = _load(d.get("summary"))
    return d


def get_run(run_id: str) -> dict | None:
    with db() as c:
        r = c.execute("SELECT * FROM runs WHERE id=?", (run_id,)).fetchone()
    return _run_row(r) if r else None


def list_runs(limit: int = 20) -> list[dict]:
    with db() as c:
        rows = c.execute("SELECT * FROM runs ORDER BY started_at DESC LIMIT ?", (limit,)).fetchall()
    return [_run_row(r) for r in rows]


def latest_run(status: str | None = None) -> dict | None:
    with db() as c:
        if status:
            r = c.execute("SELECT * FROM runs WHERE status=? ORDER BY started_at DESC LIMIT 1", (status,)).fetchone()
        else:
            r = c.execute("SELECT * FROM runs ORDER BY started_at DESC LIMIT 1").fetchone()
    return _run_row(r) if r else None


# --- stages -----------------------------------------------------------------
def upsert_stage(run_id: str, num: int, key: str, name: str, **fields: Any) -> None:
    with db() as c:
        row = c.execute("SELECT 1 FROM stages WHERE run_id=? AND num=?", (run_id, num)).fetchone()
        if not row:
            c.execute("INSERT INTO stages(run_id,num,key,name,status) VALUES (?,?,?,?,?)",
                      (run_id, num, key, name, "pending"))
        if fields:
            if "summary" in fields:
                fields["summary"] = _dump(fields["summary"])
            cols = ", ".join(f"{k}=?" for k in fields)
            c.execute(f"UPDATE stages SET {cols} WHERE run_id=? AND num=?", (*fields.values(), run_id, num))


def list_stages(run_id: str) -> list[dict]:
    with db() as c:
        rows = c.execute("SELECT * FROM stages WHERE run_id=? ORDER BY num", (run_id,)).fetchall()
    out = []
    for r in rows:
        d = dict(r)
        d["summary"] = _load(d.get("summary"))
        out.append(d)
    return out


# --- events -----------------------------------------------------------------
def add_event(run_id: str, level: str, message: str, stage_num: int | None = None, data: Any = None) -> int:
    with db() as c:
        cur = c.execute("INSERT INTO events(run_id, ts, stage_num, level, message, data) VALUES (?,?,?,?,?,?)",
                        (run_id, time.time(), stage_num, level, message, _dump(data) if data is not None else None))
        return int(cur.lastrowid)


def list_events(run_id: str, after_id: int = 0, stage_num: int | None = None, limit: int = 5000) -> list[dict]:
    q = "SELECT * FROM events WHERE run_id=? AND id>?"
    args: list[Any] = [run_id, after_id]
    if stage_num is not None:
        q += " AND stage_num=?"
        args.append(stage_num)
    q += " ORDER BY id LIMIT ?"
    args.append(limit)
    with db() as c:
        rows = c.execute(q, args).fetchall()
    out = []
    for r in rows:
        d = dict(r)
        d["data"] = _load(d.get("data"))
        out.append(d)
    return out


# --- docs -------------------------------------------------------------------
def put_doc(run_id: str, kind: str, key: str, body: Any) -> None:
    with db() as c:
        c.execute("INSERT INTO docs(run_id,kind,key,body,updated_at) VALUES (?,?,?,?,?) "
                  "ON CONFLICT(run_id,kind,key) DO UPDATE SET body=excluded.body, updated_at=excluded.updated_at",
                  (run_id, kind, key, _dump(body), time.time()))


def get_doc(run_id: str, kind: str, key: str = "") -> Any:
    with db() as c:
        r = c.execute("SELECT body FROM docs WHERE run_id=? AND kind=? AND key=?", (run_id, kind, key)).fetchone()
    return _load(r["body"]) if r else None


def list_docs(run_id: str, kind: str) -> dict[str, Any]:
    with db() as c:
        rows = c.execute("SELECT key, body FROM docs WHERE run_id=? AND kind=? ORDER BY key", (run_id, kind)).fetchall()
    return {r["key"]: _load(r["body"]) for r in rows}
