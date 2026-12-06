from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from fastapi import APIRouter, HTTPException, Query

from ..core import database as dbm
from ..core.config import DEFAULT_REPOSITORY, PERMITTED_REPOSITORIES, get_repository, settings
from ..services import git_service as gs
from ..services import repository_analyzer as ra
from ..services import behavioural_miner as bm
from .deps import resolve_run

router = APIRouter(prefix="/api/repositories", tags=["repositories"])


def _clone_state(repo: dict) -> dict:
    path = settings.repos_dir / repo["name"]
    if not (path / ".git").exists():
        return {"cloned": False, "path": str(path)}
    try:
        head = gs.git(["rev-parse", "HEAD"], cwd=path).stdout.strip()
        dirty = bool(gs.git(["status", "--porcelain"], cwd=path).stdout.strip())
    except Exception as e:
        return {"cloned": True, "error": str(e), "path": str(path)}
    return {"cloned": True, "path": str(path), "head": head, "head_matches_pin": head == repo["pinned_sha"], "dirty": dirty}


@router.get("")
def list_repositories():
    return {"default": DEFAULT_REPOSITORY, "permitted": [
        {**r, "local": _clone_state(r)} for r in PERMITTED_REPOSITORIES.values()]}


@lru_cache(maxsize=4)
def _analysis_from_clone(slug: str, sha: str) -> dict:
    repo = get_repository(slug)
    path = settings.repos_dir / repo["name"]
    if not (path / ".git").exists():
        raise HTTPException(404, "Repository is not cloned yet. Start a generation run (stage 1 clones it).")
    # analysis reads the working tree; verify it is the pristine pinned checkout first
    st = _clone_state(repo)
    if not st.get("head_matches_pin") or st.get("dirty"):
        raise HTTPException(409, f"Local clone is not the pristine pinned commit: {st}")
    return ra.analyze_repository(path, repo, sha)


def get_analysis(slug: str, run_id: str | None = None) -> tuple[dict, str]:
    repo = get_repository(slug)
    try:
        run = resolve_run(run_id)
        doc = dbm.get_doc(run["id"], "analysis", "repo")
        if doc:
            return doc, f"run {run['id']}"
    except HTTPException:
        pass
    return _analysis_from_clone(slug, repo["pinned_sha"]), "computed on demand from the pinned local clone"


@router.get("/{owner}/{name}/intelligence")
def intelligence(owner: str, name: str, run_id: str | None = None):
    slug = f"{owner}/{name}"
    a, src = get_analysis(slug, run_id)
    contracts = None
    try:
        run = resolve_run(run_id)
        contracts = dbm.get_doc(run["id"], "contracts", "repo")
    except HTTPException:
        pass
    if contracts is None:
        contracts = bm.mine(a)
    return {"source": src, "overview": a["overview"], "directory": a["directory"], "dependencies": a["dependencies"],
            "tests": {k: v for k, v in a["tests"].items() if k != "symbol_reference_counts"} | {
                "files": [{k: v for k, v in f.items() if k != "test_names"} for f in a["tests"]["files"]]},
            "docs": a["docs"], "public_api": a["public_api"], "modules": a["modules"],
            "extension_points": contracts["extension_points"], "extension_point_kinds": contracts["extension_point_kinds"],
            "contract_count": contracts["contract_count"],
            "provenance_note": "All fields here are observed facts (origin: observed) extracted by the Python AST at the pinned commit."}


@router.get("/{owner}/{name}/symbols")
def symbols(owner: str, name: str, q: str = "", module: str | None = None, kind: str | None = None,
            public_only: bool = True, limit: int = Query(200, le=1000), run_id: str | None = None):
    a, _ = get_analysis(f"{owner}/{name}", run_id)
    ql = q.lower()
    out = []
    for s in a["symbols"]:
        if public_only and not s["is_public"]:
            continue
        if module and s["module"] != module:
            continue
        if kind and s["kind"] != kind:
            continue
        if ql and ql not in s["id"].lower() and ql not in s["doc_summary"].lower():
            continue
        out.append({k: s[k] for k in ("id", "name", "kind", "module", "path", "line", "end_line", "parent", "signature",
                                      "doc_summary", "is_public", "origin", "raises") if k in s}
                   | {"exported": s.get("exported", False), "params": [p["name"] for p in s.get("params", [])]})
        if len(out) >= limit:
            break
    return {"count": len(out), "symbols": out}


@router.get("/{owner}/{name}/contracts")
def contract_list(owner: str, name: str, q: str = "", limit: int = Query(100, le=500), run_id: str | None = None):
    a, _ = get_analysis(f"{owner}/{name}", run_id)
    c = bm.mine(a)
    items = [x for x in c["contracts"] if q.lower() in x["symbol"].lower()][:limit]
    return {"count": len(items), "total": c["contract_count"], "contracts": items}


@router.get("/{owner}/{name}/source")
def source(owner: str, name: str, path: str, start: int = 1, end: int | None = None):
    """Source snippet read from the pinned commit object (never the mutable working tree)."""
    repo = get_repository(f"{owner}/{name}")
    if ".." in path or path.startswith("/"):
        raise HTTPException(400, "invalid path")
    root = settings.repos_dir / repo["name"]
    proc = gs.git(["show", f"{repo['pinned_sha']}:{path}"], cwd=root, check=False)
    if proc.returncode != 0:
        raise HTTPException(404, f"{path} not found at {repo['pinned_sha']}")
    lines = proc.stdout.splitlines()
    end = min(end or start + 60, len(lines), start + 400)
    return {"path": path, "sha": repo["pinned_sha"], "start": start, "end": end, "total_lines": len(lines),
            "code": "\n".join(lines[start - 1:end]), "origin": "observed"}
