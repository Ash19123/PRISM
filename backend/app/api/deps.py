from __future__ import annotations

from fastapi import HTTPException

from ..core import database as dbm


def resolve_run(run_id: str | None) -> dict:
    """Pick the requested run, else the most recent finished one, else the most recent."""
    if run_id:
        r = dbm.get_run(run_id)
        if not r:
            raise HTTPException(404, f"Unknown run {run_id}")
        return r
    runs = dbm.list_runs(50)
    for r in runs:
        if r["status"] != "running":
            return r
    if runs:
        return runs[0]
    raise HTTPException(404, "No pipeline runs yet. Click START GENERATION to create one.")
