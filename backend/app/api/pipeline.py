from __future__ import annotations

import asyncio
import json

from fastapi import APIRouter, HTTPException
from fastapi.responses import StreamingResponse

from ..core import database as dbm
from ..core.config import get_repository, settings
from ..schemas import RunStarted, StartRunRequest
from ..services import pipeline as pl
from .deps import resolve_run

router = APIRouter(prefix="/api/pipeline", tags=["pipeline"])


@router.post("/runs", response_model=RunStarted)
def start(req: StartRunRequest):
    if settings.read_only:
        raise HTTPException(403, "This is a read-only showcase of a recorded run. Run PRISM locally to start a generation.")
    try:
        repo = get_repository(req.repository)
    except ValueError as e:
        raise HTTPException(400, str(e))
    try:
        run_id = pl.start_run(req.repository)
    except RuntimeError as e:
        raise HTTPException(409, str(e))
    return RunStarted(run_id=run_id, repository=repo["slug"], base_commit=repo["pinned_sha"])


@router.get("/runs")
def runs(limit: int = 20):
    return {"active": pl.active_run_id(), "runs": dbm.list_runs(limit)}


@router.get("/status")
def status():
    active = pl.active_run_id()
    latest = dbm.latest_run()
    return {"active_run": active, "latest": latest, "stages": dbm.list_stages(active or latest["id"]) if (active or latest) else []}


@router.get("/stages")
def stage_catalog():
    return [{"num": n, "key": k, "name": nm} for n, k, nm in pl.STAGES]


@router.get("/runs/{run_id}")
def run_detail(run_id: str):
    run = resolve_run(run_id)
    return {"run": run, "stages": dbm.list_stages(run["id"]), "active": run["id"] == pl.active_run_id()}


@router.get("/runs/{run_id}/events")
def events(run_id: str, after: int = 0, stage: int | None = None, limit: int = 2000):
    resolve_run(run_id)
    return {"events": dbm.list_events(run_id, after, stage, limit)}


@router.get("/runs/{run_id}/stream")
async def stream(run_id: str, after: int = 0):
    """Server-Sent Events: real events persisted by the pipeline, streamed as they appear."""
    resolve_run(run_id)

    async def gen():
        last = after
        idle = 0
        while True:
            evs = dbm.list_events(run_id, last)
            for e in evs:
                last = e["id"]
                yield f"id: {e['id']}\nevent: log\ndata: {json.dumps(e)}\n\n"
            run = dbm.get_run(run_id)
            yield f"event: stages\ndata: {json.dumps(dbm.list_stages(run_id))}\n\n"
            if run and run["status"] != "running" and not evs:
                yield f"event: done\ndata: {json.dumps(run)}\n\n"
                return
            idle = 0 if evs else idle + 1
            await asyncio.sleep(1.0)

    return StreamingResponse(gen(), media_type="text/event-stream", headers={"Cache-Control": "no-cache"})
