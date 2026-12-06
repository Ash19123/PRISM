"""Behavioural contract mining.

Turns the structural analysis into *observable contracts* (what a public API promises:
parameters, defaults, raised exceptions, documented versions, tests that exercise it)
and *extension points* (hooks where new capabilities can attach). All content is derived
deterministically from the AST analysis and tagged `origin: "observed"`.
"""
from __future__ import annotations

import re

HOOK_PREFIXES = ("format_", "get_", "list_", "make_", "parse_", "resolve_", "normalize_", "shell_complete",
                 "convert", "handle_", "process_", "invoke", "to_info_dict", "add_", "register_")
VERSION_RE = re.compile(r"\.\. (versionadded|versionchanged|deprecated)::\s*([\d.]+)")
OVERRIDE_HINTS = ("override", "subclass", "customi", "extend")


def mine_contracts(analysis: dict) -> dict:
    refs = analysis["tests"]["symbol_reference_counts"]
    contracts = []
    for s in analysis["symbols"]:
        if not s["is_public"] or s["module"].split(".")[-1].startswith("_"):
            continue
        if s["kind"] == "constant":
            continue
        if s["kind"] == "method" and s["name"] != "__init__" and not (s["doc"] or s["raises"]):
            continue
        versions = [f"{k} {v}" for k, v in VERSION_RE.findall(s.get("doc", ""))][:6]
        contracts.append({
            "symbol": s["id"], "kind": s["kind"], "path": s["path"], "line": s["line"],
            "parameters": [{"name": p["name"], "default": p["default"], "kind": p["kind"]}
                           for p in s.get("params", []) if p["name"] not in ("self", "cls")],
            "documented_parameters": sorted(s.get("param_docs", {})),
            "raises": s.get("raises", [])[:8],
            "documented_versions": versions,
            "summary": s.get("doc_summary", ""),
            "tests_referencing": refs.get(s["name"], 0) if s["kind"] in ("class", "function") else None,
            "exported": s.get("exported", False),
            "origin": "observed",
        })
    return {"count": len(contracts), "contracts": contracts}


def mine_extension_points(analysis: dict) -> list[dict]:
    points: list[dict] = []
    symbols = analysis["symbols"]
    by_id = {s["id"]: s for s in symbols}

    for s in symbols:
        if not s["is_public"] or s["module"].split(".")[-1].startswith("_"):
            continue
        reasons: list[str] = []
        kind = None
        doc = (s.get("doc") or "").lower()
        if s["kind"] == "method" and s["name"].startswith(HOOK_PREFIXES):
            parent = by_id.get(f"{s['module']}.{s['parent']}")
            if parent and (parent.get("exported") or parent["name"] in ("Command", "Group", "Option", "Parameter",
                                                                       "Context", "ParamType", "Choice")):
                kind, _ = "overridable-hook", reasons.append(
                    f"method `{s['name']}` follows a hook naming pattern on public class `{s['parent']}`")
        if s["kind"] == "method" and any(h in doc for h in OVERRIDE_HINTS):
            kind = kind or "documented-override"
            reasons.append("docstring mentions overriding/subclassing/customising")
        if s["kind"] == "function" and (s["name"].endswith("_option") or s["name"] in ("option", "argument", "command", "group")):
            kind = "decorator-factory"
            reasons.append("public decorator factory that attaches parameters/commands")
        if s["kind"] == "function" and s["name"] in ("convert_type", "echo", "prompt", "confirm", "progressbar"):
            kind = kind or "public-utility"
            reasons.append("central public utility used across the library")
        if s["kind"] == "class" and s["name"] in ("ParamType", "HelpFormatter", "Context", "Command", "Group",
                                                  "Option", "Argument", "CliRunner", "Result", "BadParameter"):
            kind = kind or "extensible-class"
            reasons.append("public base class intended for composition or subclassing")
        if kind:
            points.append({"symbol": s["id"], "kind": kind, "path": s["path"], "line": s["line"],
                           "rationale": reasons, "origin": "observed"})
    return points


def mine(analysis: dict) -> dict:
    contracts = mine_contracts(analysis)
    points = mine_extension_points(analysis)
    kinds: dict[str, int] = {}
    for p in points:
        kinds[p["kind"]] = kinds.get(p["kind"], 0) + 1
    return {"contracts": contracts["contracts"], "contract_count": contracts["count"],
            "extension_points": points, "extension_point_kinds": kinds,
            "origin": "observed",
            "note": "Deterministic extraction. LLM interpretations, when enabled, are stored separately with origin='llm'."}
