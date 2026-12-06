"""Export/import a finished run so a fresh checkout can browse real recorded results.

The snapshot is simply the persisted execution record (run, stages, events, documents) of a
genuine pipeline run; importing it never fabricates anything - the UI labels it as an
imported snapshot and shows the original run id and timestamps.
"""
from __future__ import annotations

import json
from pathlib import Path

from ..core import database as dbm
from ..core.config import settings

SNAPSHOT_NAME = "run-snapshot.json"


def snapshot_path() -> Path:
    return settings.artifacts_dir / SNAPSHOT_NAME


def export_run(run_id: str) -> Path:
    with dbm.db() as c:
        run = dict(c.execute("SELECT * FROM runs WHERE id=?", (run_id,)).fetchone())
        stages = [dict(r) for r in c.execute("SELECT * FROM stages WHERE run_id=?", (run_id,))]
        events = [dict(r) for r in c.execute("SELECT * FROM events WHERE run_id=? ORDER BY id", (run_id,))]
        docs = [dict(r) for r in c.execute("SELECT * FROM docs WHERE run_id=?", (run_id,))]
    out = snapshot_path()
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps({"format": "prism.run-snapshot/v1", "run": run, "stages": stages, "events": events,
                               "docs": docs}, ensure_ascii=False), encoding="utf-8")
    return out


def import_if_empty() -> str | None:
    p = snapshot_path()
    if not p.exists() or dbm.list_runs(1):
        return None
    data = json.loads(p.read_text(encoding="utf-8"))
    with dbm.db() as c:
        r = data["run"]
        c.execute("INSERT OR REPLACE INTO runs VALUES (?,?,?,?,?,?,?,?)",
                  (r["id"], r["repo"], r["sha"], r["status"], r["started_at"], r["ended_at"], r["config"], r["summary"]))
        for s in data["stages"]:
            c.execute("INSERT OR REPLACE INTO stages VALUES (?,?,?,?,?,?,?,?,?,?)",
                      (s["run_id"], s["num"], s["key"], s["name"], s["status"], s["started_at"], s["ended_at"],
                       s["duration_s"], s["summary"], s["error"]))
        for e in data["events"]:
            c.execute("INSERT OR REPLACE INTO events VALUES (?,?,?,?,?,?,?)",
                      (e["id"], e["run_id"], e["ts"], e["stage_num"], e["level"], e["message"], e["data"]))
        for d in data["docs"]:
            c.execute("INSERT OR REPLACE INTO docs VALUES (?,?,?,?,?)",
                      (d["run_id"], d["kind"], d["key"], d["body"], d["updated_at"]))
    return data["run"]["id"]
