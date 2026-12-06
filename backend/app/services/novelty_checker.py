"""Novelty analysis: evidence-backed overlap analysis (not a proof of novelty).

Checks the pinned commit's source, tests, documentation and public API for the capability
a candidate proposes:

  1. API collision      - a proposed parameter/attribute/class/function already exists.
  2. Source overlap     - a public API docstring/param-doc already states the capability
                          (all of the candidate's concept terms inside one unit of text).
  3. Docs overlap       - documentation paragraphs that discuss the capability
                          (informational: recipes/workarounds are not built-in features).
  4. Test overlap       - existing tests whose names cover the capability (informational).
  5. Nearest APIs       - TF-IDF nearest existing public symbols (informational).

Static overlap can miss behaviour that already exists in an undocumented form; the
authoritative behavioural check is the baseline run where every new feature test must fail.
"""
from __future__ import annotations

import re
from pathlib import Path

from .repository_analyzer import find_symbol
from .text_utils import TfIdf, term_stems, token_set, tokens


def _public(s: dict) -> bool:
    return s["is_public"] and not any(p.startswith("_") for p in s["module"].split(".")[1:])


def build_units(analysis: dict) -> list[dict]:
    """Units of API text in which a capability would have to be stated."""
    units = []
    for s in analysis["symbols"]:
        if not _public(s):
            continue
        base = f"{s['id']} " + " ".join(p["name"] for p in s.get("params", []))
        units.append({"scope": "api", "symbol": s["id"], "path": s["path"], "line": s["line"],
                      "label": "signature", "text": base + " " + s.get("doc_summary", "")})
        for pname, ptext in (s.get("param_docs") or {}).items():
            units.append({"scope": "api", "symbol": s["id"], "path": s["path"], "line": s["line"],
                          "label": f":param {pname}:", "text": f"{pname} {ptext}"})
    return units


def doc_paragraphs(repo_root: Path) -> list[dict]:
    out = []
    for p in sorted((repo_root / "docs").rglob("*.md")):
        text = p.read_text(encoding="utf-8", errors="replace")
        line = 1
        for para in re.split(r"\n\s*\n", text):
            if para.strip():
                out.append({"scope": "docs", "path": p.relative_to(repo_root).as_posix(), "line": line,
                            "text": para.strip()})
            line += para.count("\n") + 2
    changes = repo_root / "CHANGES.rst"
    if changes.exists():
        text = changes.read_text(encoding="utf-8", errors="replace")
        line = 1
        for para in re.split(r"\n\s*\n", text):
            if para.strip():
                out.append({"scope": "changelog", "path": "CHANGES.rst", "line": line, "text": para.strip()})
            line += para.count("\n") + 2
    return out


def _covers(unit_text: str, stems: list[str]) -> bool:
    toks = token_set(unit_text)
    return all(s in toks for s in stems)


def _snippet(text: str, n: int = 220) -> str:
    return " ".join(text.split())[:n]


def api_collisions(cand: dict, analysis: dict) -> list[dict]:
    hits = []
    for api in cand.get("proposed_api", []):
        kind, owner, name = api["kind"], api["owner"], api["name"]
        if kind == "parameter":
            sym = find_symbol(analysis, owner)
            if sym and any(p["name"] == name for p in sym.get("params", [])):
                hits.append({"proposed": api, "existing": f"{owner}({name}=...)", "path": sym["path"], "line": sym["line"]})
        elif kind == "attribute":
            sym = find_symbol(analysis, owner)
            if sym and (name in sym.get("attrs", []) or name in sym.get("methods", [])):
                hits.append({"proposed": api, "existing": f"{owner}.{name}", "path": sym["path"], "line": sym["line"]})
        else:  # class / function / constant at module level
            sym = find_symbol(analysis, f"{owner}.{name}")
            if sym:
                hits.append({"proposed": api, "existing": f"{owner}.{name}", "path": sym["path"], "line": sym["line"]})
    return hits


def check_candidate(cand: dict, analysis: dict, units: list[dict], paragraphs: list[dict],
                    tfidf: TfIdf, symbol_vectors: list[tuple[dict, dict]]) -> dict:
    stems = term_stems(cand.get("concept_terms", []))
    collisions = api_collisions(cand, analysis)

    src_hits = [u for u in units if stems and _covers(u["text"], stems)]
    doc_hits = [p for p in paragraphs if stems and _covers(p["text"], stems)]
    test_hits = []
    for f in analysis["tests"]["files"]:
        for name in f["test_names"]:
            if stems and _covers(name + " " + f["path"], stems):
                test_hits.append({"path": f["path"], "test": name})

    query = tfidf.vec(tokens(" ".join([cand["title"], cand["capability"], " ".join(cand.get("keywords", []))])))
    scored = sorted(((TfIdf.cosine(query, v), s) for s, v in symbol_vectors), key=lambda x: -x[0])
    nearest, seen = [], set()
    for score, s in scored:
        key = s["parent"] or s["id"]
        if key in seen:
            continue
        seen.add(key)
        nearest.append({"symbol": s["id"], "path": s["path"], "line": s["line"], "score": round(score, 3),
                        "summary": s["doc_summary"][:140]})
        if len(nearest) == 5:
            break

    reasons = []
    for c in collisions:
        reasons.append(f"API already exists at baseline: {c['existing']} ({c['path']}:{c['line']})")
    for h in src_hits[:3]:
        reasons.append(f"existing public API already states the capability: {h['symbol']} {h['label']} "
                       f"({h['path']}:{h['line']}) - \"{_snippet(h['text'], 120)}\"")
    status = "rejected" if (collisions or src_hits) else "passed"
    return {
        "status": status, "reasons": reasons, "concept_terms": cand.get("concept_terms", []),
        "api_collisions": collisions,
        "source_overlap": [{"symbol": h["symbol"], "path": h["path"], "line": h["line"], "unit": h["label"],
                            "snippet": _snippet(h["text"])} for h in src_hits[:8]],
        "docs_overlap": [{"path": p["path"], "line": p["line"], "snippet": _snippet(p["text"])} for p in doc_hits[:6]],
        "docs_overlap_count": len(doc_hits),
        "test_overlap": test_hits[:8], "test_overlap_count": len(test_hits),
        "nearest_apis": nearest,
        "interpretation": ("Docs overlap is informational: documentation describing a workaround/recipe is not "
                           "a built-in feature. Rejection requires an API collision or a public API that already "
                           "states the capability."),
        "limits": "Evidence-backed overlap analysis, not a proof of novelty. The behavioural check "
                  "(feature tests must fail on the untouched baseline) is run later in Docker/Harbor.",
    }


def run(candidates: list[dict], analysis: dict, repo_root: Path) -> dict[str, dict]:
    units = build_units(analysis)
    paragraphs = doc_paragraphs(repo_root)
    syms = [s for s in analysis["symbols"] if _public(s) and s["kind"] in ("class", "function", "method")]
    corpus = [tokens(f"{s['id']} {s['doc_summary']} " + " ".join(s.get("param_docs", {}).values())) for s in syms]
    tf = TfIdf(corpus)
    vectors = [(s, tf.vec(toks)) for s, toks in zip(syms, corpus)]
    return {c["slug"]: check_candidate(c, analysis, units, paragraphs, tf, vectors) for c in candidates}
