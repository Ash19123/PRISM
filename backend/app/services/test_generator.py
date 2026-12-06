"""Feature test handling and static validation.

Tests are specification-derived: each acceptance criterion of the candidate must be exercised
by at least one test (tagged AC-n in the docstring or `test_acN_` in the name). They must be
independent of the reference solution: no reading of patches/solutions, no private-API
imports from the library under test.
"""
from __future__ import annotations

import ast
import re
from pathlib import Path

from . import llm

AC_RE = re.compile(r"AC-(\d+)")
NAME_RE = re.compile(r"test_ac(\d+)")
LEAK_STRINGS = ("reference.patch", "solve.sh", "/solution", "candidate.json", "oracle")


def load_tests(cand: dict) -> dict[str, str]:
    return {Path(p).name: Path(p).read_text(encoding="utf-8") for p in cand.get("bundle", {}).get("test_paths", [])}


def generate_with_llm(cand: dict, log=None) -> dict[str, str]:
    if not llm.configured():
        return {}
    try:
        text = llm.complete(
            "Write a pytest file testing ONLY via the specification below (no knowledge of any implementation). "
            "Tag each test docstring with the acceptance criterion id (AC-n).\n\n"
            + cand["specification"] + "\nCriteria:\n" + "\n".join(f"{a['id']}: {a['text']}" for a in cand["acceptance_criteria"]),
            system="You write rigorous, implementation-independent pytest tests.")
        m = re.search(r"```(?:python)?\s*(.*?)```", text, re.S)
        return {f"test_prism_{cand['slug'].replace('-', '_')}.py": (m.group(1) if m else text)}
    except Exception as e:
        if log:
            log("warning", f"LLM test generation failed: {e}")
        return {}


def validate_tests(cand: dict, files: dict[str, str]) -> dict:
    problems: list[str] = []
    tests: list[dict] = []
    coverage: dict[str, list[str]] = {a["id"]: [] for a in cand["acceptance_criteria"]}
    if not files:
        return {"status": "failed", "problems": ["no feature test files"], "tests": [], "criteria_coverage": coverage}
    for fname, text in files.items():
        if not re.fullmatch(r"test_prism_[a-z0-9_]+\.py", fname):
            problems.append(f"{fname}: file name must match test_prism_*.py")
        try:
            tree = ast.parse(text)
        except SyntaxError as e:
            problems.append(f"{fname}: syntax error {e}")
            continue
        for needle in LEAK_STRINGS:
            if needle in text:
                problems.append(f"{fname}: references '{needle}' (tests must not depend on the solution)")
        for n in ast.walk(tree):
            if isinstance(n, ast.ImportFrom) and n.module and re.search(r"(^|\.)_\w+", n.module) and n.module.startswith("click"):
                problems.append(f"{fname}: imports private module {n.module}")
            if isinstance(n, ast.Attribute) and n.attr.startswith("_") and not n.attr.startswith("__") \
                    and isinstance(n.value, ast.Name) and n.value.id == "click":
                problems.append(f"{fname}: uses private attribute click.{n.attr}")
        for n in tree.body:
            if isinstance(n, ast.FunctionDef) and n.name.startswith("test_"):
                doc = ast.get_docstring(n) or ""
                ids = {f"AC-{x}" for x in AC_RE.findall(doc)} | {f"AC-{x}" for x in NAME_RE.findall(n.name)}
                parametrized = any("parametrize" in (ast.unparse(d) if hasattr(ast, "unparse") else "")
                                   for d in n.decorator_list)
                asserts = sum(isinstance(x, ast.Assert) for x in ast.walk(n)) + \
                    sum(1 for x in ast.walk(n) if isinstance(x, ast.With) and "raises" in ast.unparse(x))
                tests.append({"file": fname, "name": n.name, "criteria": sorted(ids), "parametrized": parametrized,
                              "assertions": asserts, "line": n.lineno, "doc": doc.splitlines()[0] if doc else ""})
                if asserts == 0:
                    problems.append(f"{fname}::{n.name} has no assertions")
                for i in ids:
                    if i in coverage:
                        coverage[i].append(n.name)
    for ac, names in coverage.items():
        if not names:
            problems.append(f"acceptance criterion {ac} is not exercised by any test")
    return {"status": "failed" if problems else "passed", "problems": problems, "tests": tests,
            "test_function_count": len(tests), "assertion_count": sum(t["assertions"] for t in tests),
            "criteria_coverage": coverage,
            "checks": ["syntax valid", "every acceptance criterion has >= 1 tagged test", "no assertion-free tests",
                       "no references to the solution, patch or candidate files", "no private click imports"]}
