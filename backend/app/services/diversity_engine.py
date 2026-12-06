"""Behavioural diversity analysis.

Each candidate is reduced to a structured behavioural profile (category, API surface,
affected symbols, interactions, test-scenario categories, acceptance-criteria text). Pairs
are compared on every dimension; TF-IDF text similarity is only *one* supporting signal.
The accept/reject decision uses structured rules, so a high text similarity alone is not the
only way to be flagged, and a low one cannot hide a shared category + shared symbols.
"""
from __future__ import annotations

from .text_utils import TfIdf, jaccard, token_set, tokens

# Decision thresholds (documented in docs/TECHNICAL_REPORT.md)
SYMBOL_DUP = 0.5       # same category and >= this symbol overlap  -> duplicate
SYMBOL_HARD_DUP = 0.75  # this much symbol overlap alone           -> duplicate
API_DUP = 0.5          # same category and >= this API-surface overlap -> duplicate
TEXT_DUP = 0.6         # text similarity alone                      -> duplicate
TEXT_SIMILAR = 0.35


def profile(c: dict) -> dict:
    return {
        "slug": c["slug"], "category": c["category"],
        "symbols": sorted(set(c["affected_symbols"])),
        "api_surface": sorted(set(c.get("api_surface", []))),
        "files": sorted(set(c["affected_files"])),
        "interactions": sorted(set(c.get("interactions", []))),
        "scenarios": sorted(set(c.get("test_scenarios", []))),
        "criteria": [a["text"] for a in c["acceptance_criteria"]],
    }


def _text(c: dict) -> str:
    return " ".join([c["title"], c["capability"], c["specification"],
                     " ".join(a["text"] for a in c["acceptance_criteria"])])


def compare(a: dict, b: dict, text_sim: float) -> dict:
    pa, pb = profile(a), profile(b)
    sym = jaccard(set(pa["symbols"]), set(pb["symbols"]))
    api = jaccard(token_set(" ".join(pa["api_surface"])), token_set(" ".join(pb["api_surface"])))
    scen = jaccard(token_set(" ".join(pa["scenarios"])), token_set(" ".join(pb["scenarios"])))
    inter = jaccard(token_set(" ".join(pa["interactions"])), token_set(" ".join(pb["interactions"])))
    files = jaccard(set(pa["files"]), set(pb["files"]))
    same_cat = pa["category"] == pb["category"]

    reasons = []
    if same_cat and sym >= SYMBOL_DUP:
        reasons.append(f"same behavioural category '{pa['category']}' and {sym:.0%} shared affected symbols")
    if sym >= SYMBOL_HARD_DUP:
        reasons.append(f"{sym:.0%} of affected symbols are shared")
    if same_cat and api >= API_DUP:
        reasons.append(f"same category and {api:.0%} overlap in API surface")
    if text_sim >= TEXT_DUP:
        reasons.append(f"specification text similarity {text_sim:.2f} >= {TEXT_DUP}")
    verdict = "duplicate" if reasons else ("similar" if (same_cat or sym >= 0.3 or text_sim >= TEXT_SIMILAR) else "distinct")
    return {"a": a["slug"], "b": b["slug"], "verdict": verdict, "reasons": reasons,
            "same_category": same_cat, "symbol_jaccard": round(sym, 3), "api_jaccard": round(api, 3),
            "scenario_jaccard": round(scen, 3), "interaction_jaccard": round(inter, 3),
            "file_jaccard": round(files, 3), "text_similarity": round(text_sim, 3)}


def analyse(candidates: list[dict], eligible: list[str]) -> dict:
    """`candidates` in priority order; `eligible` = slugs that passed earlier gates.

    Greedy selection: a candidate is accepted unless it duplicates an already accepted one.
    The full pairwise matrix over *all* candidates is returned for inspection.
    """
    docs = [tokens(_text(c)) for c in candidates]
    tf = TfIdf(docs)
    vecs = [tf.vec(d) for d in docs]
    idx = {c["slug"]: i for i, c in enumerate(candidates)}

    pairs = {}
    for i, a in enumerate(candidates):
        for j in range(i + 1, len(candidates)):
            b = candidates[j]
            pairs[(a["slug"], b["slug"])] = compare(a, b, TfIdf.cosine(vecs[i], vecs[j]))

    def pair(x: str, y: str) -> dict:
        return pairs.get((x, y)) or pairs[(y, x)]

    accepted: list[str] = []
    decisions: dict[str, dict] = {}
    for c in candidates:
        s = c["slug"]
        if s not in eligible:
            decisions[s] = {"status": "skipped", "reasons": ["rejected at an earlier gate"], "compared_with": []}
            continue
        dups = [pair(s, a) for a in accepted if pair(s, a)["verdict"] == "duplicate"]
        if dups:
            d = dups[0]
            other = d["a"] if d["b"] == s else d["b"]
            decisions[s] = {"status": "rejected",
                            "reasons": [f"behaviourally redundant with {other}: " + "; ".join(d["reasons"])],
                            "duplicate_of": other,
                            "compared_with": [pair(s, a) for a in accepted]}
        else:
            decisions[s] = {"status": "passed", "reasons": [], "compared_with": [pair(s, a) for a in accepted]}
            accepted.append(s)

    matrix = {"slugs": [c["slug"] for c in candidates],
              "text_similarity": [[1.0 if i == j else round(TfIdf.cosine(vecs[i], vecs[j]), 3)
                                   for j in range(len(candidates))] for i in range(len(candidates))],
              "symbol_jaccard": [[1.0 if a == b else pair(a, b)["symbol_jaccard"] for b in idx] for a in idx],
              "verdicts": [[None if a == b else pair(a, b)["verdict"] for b in idx] for a in idx]}
    return {"decisions": decisions, "accepted_order": accepted, "pairs": list(pairs.values()),
            "matrix": matrix, "profiles": {c["slug"]: profile(c) for c in candidates},
            "thresholds": {"symbol_dup": SYMBOL_DUP, "symbol_hard_dup": SYMBOL_HARD_DUP, "api_dup": API_DUP,
                           "text_dup": TEXT_DUP, "text_similar": TEXT_SIMILAR},
            "method": "Structured behavioural comparison (category, symbols, API surface, scenarios, "
                      "interactions) with TF-IDF text similarity as a supporting signal only."}
