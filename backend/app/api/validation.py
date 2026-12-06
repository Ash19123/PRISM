from __future__ import annotations

from fastapi import APIRouter, HTTPException

from ..core import database as dbm
from ..models.certificate import verify_seal
from .deps import resolve_run

router = APIRouter(prefix="/api/validation", tags=["validation"])


@router.get("/certificates")
def certificates(run_id: str | None = None):
    run = resolve_run(run_id)
    certs = dbm.list_docs(run["id"], "certificate")
    base = dbm.get_doc(run["id"], "baseline", "tests")
    return {"run_id": run["id"], "run_status": run["status"], "baseline_suite": base,
            "certificates": [{**c, "seal_valid": verify_seal(c)} for c in certs.values()]}


@router.get("/certificates/{task_id}")
def certificate(task_id: str, run_id: str | None = None):
    run = resolve_run(run_id)
    c = dbm.get_doc(run["id"], "certificate", task_id)
    if not c:
        raise HTTPException(404, f"No certificate {task_id} in run {run['id']}")
    return {**c, "seal_valid": verify_seal(c)}


@router.get("/summary")
def summary(run_id: str | None = None):
    try:
        run = resolve_run(run_id)
    except HTTPException:
        return {"run": None}
    certs = list(dbm.list_docs(run["id"], "certificate").values())
    cands = list(dbm.list_docs(run["id"], "candidate").values())
    return {
        "run": run, "stages": dbm.list_stages(run["id"]),
        "candidates": len(cands), "accepted": sum(c["status"] == "accepted" for c in cands),
        "rejected": sum(c["status"] == "rejected" for c in cands),
        "certified": sum(c["overall_status"] == "certified" for c in certs), "certificates": len(certs),
        "harbor": [{"task_id": c["task_id"], "task_name": c["task_name"], "baseline_reward": c["baseline"]["reward"],
                    "oracle_reward": c["oracle"]["reward"], "overall": c["overall_status"]} for c in certs],
        "baseline_suite": dbm.get_doc(run["id"], "baseline", "tests"),
        "git": dbm.get_doc(run["id"], "baseline", "git"),
    }
