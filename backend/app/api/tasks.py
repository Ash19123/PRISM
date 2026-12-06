from __future__ import annotations

from fastapi import APIRouter, HTTPException

from ..core import database as dbm
from .deps import resolve_run

router = APIRouter(prefix="/api/tasks", tags=["tasks"])

LIGHT = ("slug", "title", "category", "change_type", "status", "task_id", "task_name", "rejected_at_stage",
         "rejection_reasons", "capability", "user_problem", "priority", "source", "validation_round", "difficulty")


def _light(c: dict) -> dict:
    d = {k: c.get(k) for k in LIGHT}
    d["checks"] = {k: (v.get("status") if isinstance(v, dict) else None) for k, v in c.get("checks", {}).items()}
    d["certificate_status"] = (c.get("certificate") or {}).get("overall_status")
    d["affected_files"] = c.get("affected_files")
    d["affected_symbols"] = c.get("affected_symbols")
    return d


@router.get("")
def list_tasks(run_id: str | None = None):
    run = resolve_run(run_id)
    docs = dbm.list_docs(run["id"], "candidate")
    items = [_light(c) for c in docs.values()]
    items.sort(key=lambda c: (c["status"] != "accepted", c.get("task_id") or "zzz", c.get("priority") or 0))
    return {"run_id": run["id"], "run_status": run["status"], "candidates": items,
            "counts": {"accepted": sum(c["status"] == "accepted" for c in items),
                       "rejected": sum(c["status"] == "rejected" for c in items), "total": len(items)}}


@router.get("/diversity")
def diversity(run_id: str | None = None):
    run = resolve_run(run_id)
    doc = dbm.get_doc(run["id"], "diversity", "matrix")
    if not doc:
        raise HTTPException(404, "Diversity analysis (stage 8) has not completed for this run")
    docs = dbm.list_docs(run["id"], "candidate")
    meta = {s: {"title": c["title"], "status": c["status"], "task_id": c.get("task_id"), "category": c["category"],
                "rejected_at_stage": c.get("rejected_at_stage")} for s, c in docs.items()}
    return {"run_id": run["id"], **doc, "candidates": meta}


@router.get("/{slug}")
def task_detail(slug: str, run_id: str | None = None):
    run = resolve_run(run_id)
    c = dbm.get_doc(run["id"], "candidate", slug)
    if not c:
        raise HTTPException(404, f"Unknown candidate {slug}")
    c = dict(c)
    c.pop("bundle", None)
    return {"run_id": run["id"], "candidate": c}
