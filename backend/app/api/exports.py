from __future__ import annotations

import io
import zipfile
from pathlib import Path

from fastapi import APIRouter, HTTPException
from fastapi.responses import Response

from ..core import database as dbm
from ..core.config import settings
from .deps import resolve_run

router = APIRouter(prefix="/api/exports", tags=["exports"])


def _task_dir(name: str) -> Path:
    d = (settings.tasks_dir / name).resolve()
    if settings.tasks_dir.resolve() not in d.parents or not d.is_dir():
        raise HTTPException(404, f"Unknown task package {name}")
    return d


@router.get("")
def list_exports(run_id: str | None = None):
    run = resolve_run(run_id)
    cands = [c for c in dbm.list_docs(run["id"], "candidate").values() if c.get("task_dir")]
    out = []
    for c in sorted(cands, key=lambda x: x.get("task_id", "")):
        cert = c.get("certificate") or {}
        d = settings.root / c["task_dir"]
        out.append({
            "task_id": c["task_id"], "task_name": c["task_name"], "slug": c["slug"], "title": c["title"],
            "status": c["status"], "export_dir": c["task_dir"], "exists_on_disk": d.is_dir(),
            "structure": (c.get("checks", {}).get("package") or {}),
            "baseline": {"reward": (c["checks"].get("harbor_baseline") or {}).get("reward"),
                         "command": (c["checks"].get("harbor_baseline") or {}).get("command"),
                         "duration_s": (c["checks"].get("harbor_baseline") or {}).get("duration_s"),
                         "log_tail": (c["checks"].get("harbor_baseline") or {}).get("log_tail"),
                         "grading": (c["checks"].get("harbor_baseline") or {}).get("grading")},
            "oracle": {"reward": (c["checks"].get("harbor_oracle") or {}).get("reward"),
                       "command": (c["checks"].get("harbor_oracle") or {}).get("command"),
                       "duration_s": (c["checks"].get("harbor_oracle") or {}).get("duration_s"),
                       "log_tail": (c["checks"].get("harbor_oracle") or {}).get("log_tail"),
                       "grading": (c["checks"].get("harbor_oracle") or {}).get("grading")},
            "certificate_status": cert.get("overall_status"),
            "harbor_valid": cert.get("baseline", {}).get("status") == "passed" and cert.get("oracle", {}).get("status") == "passed",
            "license": cert.get("license"), "base_commit": cert.get("base_commit"), "repository": cert.get("repository_url"),
        })
    return {"run_id": run["id"], "exports_root": str(settings.tasks_dir), "tasks": out}


@router.get("/{name}/files")
def files(name: str):
    d = _task_dir(name)
    return {"name": name, "files": [{"path": p.relative_to(d).as_posix(), "size": p.stat().st_size}
                                    for p in sorted(d.rglob("*")) if p.is_file()]}


@router.get("/{name}/file")
def read_file(name: str, path: str):
    d = _task_dir(name)
    p = (d / path).resolve()
    if d.resolve() not in p.parents or not p.is_file():
        raise HTTPException(404, "file not found")
    return {"path": path, "content": p.read_text(encoding="utf-8", errors="replace")[:200_000]}


@router.get("/{name}/download")
def download(name: str):
    d = _task_dir(name)
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for p in sorted(d.rglob("*")):
            if p.is_file():
                z.write(p, f"{name}/{p.relative_to(d).as_posix()}")
    return Response(buf.getvalue(), media_type="application/zip",
                    headers={"Content-Disposition": f'attachment; filename="{name}.zip"'})
