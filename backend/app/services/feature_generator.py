"""Feature candidate generation, grounding and the change-type gate.

Candidate sources
  * `library`  - candidate bundles (spec + reference patch + tests) authored by a coding
                 agent (Claude Code) during development and stored under
                 backend/data/candidates. They are *not* runtime LLM output and are
                 labelled as such everywhere.
  * `llm`      - optional runtime proposals from the configured model. These are
                 proposal-only; without a bundle they cannot be accepted.

Whatever the source, every candidate is grounded in the repository analysis (files and
symbols must exist at the pinned commit) and must pass the deterministic gates.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

from . import llm
from .git_service import file_exists_at
from .repository_analyzer import find_symbol

BUGFIX_TITLE = re.compile(r"^\s*(fix|bug|hotfix|resolve|patch|correct)\b", re.I)
BUGFIX_WORDS = re.compile(r"\b(bug|crash(?:es)?|regression|defect|typo|incorrect(?:ly)?|broken|wrong)\b", re.I)
ALLOWED_TYPES = {"feature", "behaviour_change"}


def load_library(candidates_dir: Path, source: dict | None = None) -> list[dict]:
    cands = []
    for d in sorted(candidates_dir.iterdir()):
        spec = d / "candidate.json"
        if not spec.exists():
            continue
        c = json.loads(spec.read_text(encoding="utf-8"))
        patch = d / "reference.patch"
        tests = sorted(d.glob("test_prism_*.py"))
        c["source"] = {**(source or {"kind": "library",
                                     "label": "stored bundle authored by coding agent (Claude Code)"}),
                       "path": f"{candidates_dir.name}/{d.name}"}
        c["bundle"] = {"has_patch": patch.exists(), "has_tests": bool(tests),
                       "patch_path": str(patch) if patch.exists() else None,
                       "test_paths": [str(t) for t in tests]}
        cands.append(c)
    cands.sort(key=lambda c: (c.get("priority", 100), c["slug"]))
    return cands


def propose_with_llm(analysis: dict, contracts: dict, n: int = 4, log=None) -> list[dict]:
    """Ask the configured model for extra feature proposals (proposal-only)."""
    if not llm.configured():
        return []
    sample = [p["symbol"] for p in contracts["extension_points"][:40]]
    prompt = (
        "You are proposing NEW FEATURES (never bug fixes) for the Python library "
        f"{analysis['overview']['slug']} at commit {analysis['overview']['sha']}.\n"
        f"Existing extension points: {json.dumps(sample)}\n"
        f"Return a JSON array of {n} objects with keys: slug, title, category, user_problem, capability, "
        "specification, acceptance_criteria (list of strings), affected_symbols (fully qualified, from the list), "
        "proposed_api (list of {kind, owner, name}), concept_terms, keywords."
    )
    try:
        items = llm.complete_json(prompt, system="You design benchmark feature tasks for coding agents.")
    except Exception as e:  # network/parse errors must not break the pipeline
        if log:
            log("warning", f"LLM proposal request failed: {e}")
        return []
    out = []
    for it in items if isinstance(items, list) else []:
        it["change_type"] = it.get("change_type", "feature")
        it["acceptance_criteria"] = [{"id": f"AC-{i+1}", "text": t} for i, t in enumerate(it.get("acceptance_criteria", []))]
        it["priority"] = 500
        # Fill every field later gates read; files are derived from the symbols the model named.
        it.setdefault("affected_symbols", [])
        it["affected_files"] = sorted({s["path"] for sid in it["affected_symbols"]
                                       if (s := find_symbol(analysis, sid))})
        for key in ("proposed_api", "concept_terms", "keywords", "edge_cases", "api_surface",
                    "interactions", "test_scenarios", "expected_behaviour"):
            it.setdefault(key, [])
        it.setdefault("category", "uncategorised")
        it["source"] = {"kind": "llm", "label": f"proposed by {llm.status()['model']} (runtime LLM)"}
        it["bundle"] = {"has_patch": False, "has_tests": False, "patch_path": None, "test_paths": []}
        it.setdefault("authored_by", {"kind": "llm", "model": llm.status()["model"]})
        out.append(it)
    return out


def resolve_symbol(analysis: dict, symbol_id: str) -> dict | None:
    s = find_symbol(analysis, symbol_id)
    if s:
        return {"id": symbol_id, "path": s["path"], "line": s["line"], "kind": s["kind"], "found": True}
    if "." in symbol_id:
        parent_id, attr = symbol_id.rsplit(".", 1)
        parent = find_symbol(analysis, parent_id)
        if parent and parent["kind"] == "class" and attr in parent.get("attrs", []):
            return {"id": symbol_id, "path": parent["path"], "line": parent["line"], "kind": "attribute", "found": True}
    return None


def ground(cand: dict, analysis: dict, repo_path: Path, sha: str, extension_points: list[dict]) -> dict:
    """Provenance: do the claimed files and symbols exist at the pinned commit?"""
    files = [{"path": f, "exists_at_baseline": file_exists_at(repo_path, sha, f)} for f in cand["affected_files"]]
    # New files introduced by the feature are not required to pre-exist, but source files that are *modified* are.
    symbols = []
    for sid in cand["affected_symbols"]:
        r = resolve_symbol(analysis, sid)
        symbols.append(r or {"id": sid, "found": False})
    eps = [p for p in extension_points if p["symbol"] in cand["affected_symbols"]
           or any(p["symbol"].startswith(sid + ".") for sid in cand["affected_symbols"])]
    ok = all(f["exists_at_baseline"] for f in files) and all(s["found"] for s in symbols)
    return {"status": "passed" if ok else "failed", "files": files, "symbols": symbols,
            "extension_points": [{"symbol": p["symbol"], "kind": p["kind"]} for p in eps[:12]],
            "origin": "observed"}


def change_type_gate(cand: dict) -> dict:
    """Reject bug fixes and non-feature work (docs / refactor / test-only)."""
    reasons = []
    declared = cand.get("change_type")
    if declared not in ALLOWED_TYPES:
        reasons.append(f"declared change_type={declared!r} is not a feature or behaviour change")
    title, capability = cand.get("title", ""), cand.get("capability", "")
    if BUGFIX_TITLE.search(title):
        reasons.append(f"title reads as a bug fix: {title!r}")
    if not cand.get("proposed_api") and BUGFIX_WORDS.search(title + " " + capability + " " + cand.get("user_problem", "")):
        reasons.append("no new API is introduced and the text describes a defect (bug/crash/incorrect/typo)")
    return {"status": "rejected" if reasons else "passed", "reasons": reasons,
            "declared_change_type": declared}
