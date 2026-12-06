"""Feature-targeted mutation testing.

Mutants are generated *only inside the lines added by the reference patch*, so every
mutation corresponds to code that implements the new feature. Operators mirror classic
faults of feature code:

  compare          ==/!=, </<=, >/>=, in/not in, is/is not   (boundary conditions)
  boolop           and <-> or
  negate_condition `if x:` -> `if not (x):`
  branch_removed   `if x:` -> `if False:`                    (remove a conditional branch)
  raise_removed    `raise E` -> `pass`                       (remove a validation check)
  constant         numbers +1, booleans flipped              (alter defaults / limits)
  statement_removed attribute/subscript assignments and bare calls -> `pass`
                                                             (break an API interaction)
  return_none      `return x` -> `return None`

Mutants are syntax-checked on the host (compile only, never executed). They are executed
inside Docker by container_scripts/runner.py. Survivors are reported, never hidden.
"""
from __future__ import annotations

import ast
import re
from pathlib import Path

CMP_SWAP = {ast.Eq: "!=", ast.NotEq: "==", ast.Lt: "<=", ast.LtE: "<", ast.Gt: ">=", ast.GtE: ">",
            ast.In: "not in", ast.NotIn: "in", ast.Is: "is not", ast.IsNot: "is"}
CMP_TOKEN = re.compile(rb"not\s+in|is\s+not|==|!=|<=|>=|<|>|\bin\b|\bis\b")
OPERATOR_DOC = {
    "compare": "Swap a comparison operator", "boolop": "Swap and/or", "negate_condition": "Negate a condition",
    "branch_removed": "Disable a conditional branch", "raise_removed": "Remove a raise (validation check)",
    "constant": "Change a constant / default", "statement_removed": "Remove a state/API interaction statement",
    "return_none": "Make a function return None",
}


class _Source:
    def __init__(self, data: bytes):
        self.data = data
        self.starts = [0]
        for m in re.finditer(rb"\n", data):
            self.starts.append(m.end())

    def off(self, line: int, col: int) -> int:
        return self.starts[line - 1] + col

    def span(self, node: ast.AST) -> tuple[int, int]:
        return self.off(node.lineno, node.col_offset), self.off(node.end_lineno, node.end_col_offset)

    def text(self, a: int, b: int) -> str:
        return self.data[a:b].decode("utf-8", "replace")

    def line_text(self, line: int) -> str:
        end = self.starts[line] if line < len(self.starts) else len(self.data)
        return self.data[self.starts[line - 1]:end].decode("utf-8", "replace").strip()


def _docstring_nodes(tree: ast.AST) -> set[int]:
    ids = set()
    for n in ast.walk(tree):
        if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef, ast.Module)) and n.body:
            first = n.body[0]
            if isinstance(first, ast.Expr) and isinstance(first.value, ast.Constant) and isinstance(first.value.value, str):
                ids.add(id(first))
                ids.add(id(first.value))
    return ids


def _raw_mutants(path: str, data: bytes, ranges: list[tuple[int, int]]) -> list[dict]:
    tree = ast.parse(data)
    src = _Source(data)
    skip = _docstring_nodes(tree)
    out: list[dict] = []

    def inside(node: ast.AST) -> bool:
        ln = getattr(node, "lineno", None)
        return ln is not None and any(a <= ln <= b for a, b in ranges)

    def add(op: str, node: ast.AST, a: int, b: int, repl: str, what: str) -> None:
        orig = src.text(a, b)
        if orig == repl:
            return
        out.append({"file": path, "operator": op, "line": node.lineno, "start": a, "end": b, "original": orig,
                    "replacement": repl, "description": f"{OPERATOR_DOC[op]}: `{orig.strip()[:60]}` -> `{repl.strip()[:60]}` ({what})",
                    "code": src.line_text(node.lineno)[:140]})

    for n in ast.walk(tree):
        if id(n) in skip or not inside(n):
            continue
        if isinstance(n, ast.Compare) and len(n.ops) == 1:
            la, lb = src.span(n.left)
            ra, _rb = src.span(n.comparators[0])
            m = CMP_TOKEN.search(src.data[lb:ra])
            repl = CMP_SWAP.get(type(n.ops[0]))
            if m and repl:
                add("compare", n, lb + m.start(), lb + m.end(), repl, "comparison")
        elif isinstance(n, ast.BoolOp) and len(n.values) == 2:
            _a, lb = src.span(n.values[0])
            ra, _b = src.span(n.values[1])
            m = re.search(rb"\band\b|\bor\b", src.data[lb:ra])
            if m:
                add("boolop", n, lb + m.start(), lb + m.end(), "or" if m.group() == b"and" else "and", "boolean operator")
        elif isinstance(n, (ast.If, ast.IfExp, ast.While)):
            a, b = src.span(n.test)
            if not isinstance(n.test, ast.Constant):
                add("negate_condition", n, a, b, f"not ({src.text(a, b)})", "condition")
                if isinstance(n, ast.If):
                    add("branch_removed", n, a, b, "False", "branch")
        elif isinstance(n, ast.Raise) and n.exc is not None:
            a, b = src.span(n)
            add("raise_removed", n, a, b, "pass", "validation")
        elif isinstance(n, ast.Constant) and not isinstance(n.value, (str, bytes, type(None), type(...))) and id(n) not in skip:
            a, b = src.span(n)
            if isinstance(n.value, bool):
                add("constant", n, a, b, "False" if n.value else "True", "boolean")
            elif isinstance(n.value, (int, float)):
                add("constant", n, a, b, str(n.value + 1) if n.value != 0 else "1", "number")
        elif isinstance(n, (ast.Assign, ast.AugAssign)):
            targets = n.targets if isinstance(n, ast.Assign) else [n.target]
            if any(isinstance(t, (ast.Attribute, ast.Subscript)) for t in targets):
                a, b = src.span(n)
                add("statement_removed", n, a, b, "pass", "assignment")
        elif isinstance(n, ast.Expr) and isinstance(n.value, ast.Call):
            call = ast.unparse(n.value.func)
            if not call.startswith("super"):
                a, b = src.span(n)
                add("statement_removed", n, a, b, "pass", "call")
        elif isinstance(n, ast.Return) and n.value is not None and not (
                isinstance(n.value, ast.Constant) and n.value.value is None):
            a, b = src.span(n)
            add("return_none", n, a, b, "return None", "return value")
    return out


def generate(patched_root: Path, added_ranges: dict[str, list[tuple[int, int]]], max_mutants: int = 30) -> dict:
    """Generate, syntax-check and select mutants for the patched tree."""
    pool: list[dict] = []
    for rel, ranges in sorted(added_ranges.items()):
        if not rel.endswith(".py"):
            continue
        data = (patched_root / rel).read_bytes()
        pool.extend(_raw_mutants(rel, data, ranges))

    valid, invalid = [], 0
    seen = set()
    for m in pool:
        key = (m["file"], m["start"], m["end"], m["replacement"])
        if key in seen:
            continue
        seen.add(key)
        data = (patched_root / m["file"]).read_bytes()
        mutated = data[:m["start"]] + m["replacement"].encode() + data[m["end"]:]
        try:
            compile(mutated, m["file"], "exec")
        except (SyntaxError, ValueError):
            invalid += 1
            continue
        valid.append(m)

    # Deterministic, operator-balanced selection capped at max_mutants.
    ordered = sorted(valid, key=lambda x: (x["file"], x["line"], x["start"]))
    if len(ordered) <= max_mutants:
        selected = ordered
    else:
        by_op: dict[str, list[dict]] = {}
        for m in ordered:
            by_op.setdefault(m["operator"], []).append(m)
        quota = {op: max(1, round(max_mutants * len(lst) / len(ordered))) for op, lst in by_op.items()}
        while sum(quota.values()) > max_mutants:
            quota[max(quota, key=quota.get)] -= 1
        selected = []
        for op in sorted(by_op):
            lst, q = by_op[op], min(quota[op], len(by_op[op]))
            selected += [lst[int(i * len(lst) / q)] for i in range(q)]
    selected.sort(key=lambda x: (x["file"], x["line"], x["start"]))
    for i, m in enumerate(selected, 1):
        m["id"] = f"M{i:02d}"
    return {"mutants": selected, "generated": len(pool), "syntactically_valid": len(valid),
            "syntax_invalid_discarded": invalid, "selected": len(selected),
            "operators": sorted({m["operator"] for m in selected})}


def score(results: list[dict], mutants: list[dict]) -> dict:
    by_id = {m["id"]: m for m in mutants}
    rows, killed, surviving = [], 0, []
    for r in results:
        m = by_id.get(r["id"], {})
        detected = r["status"] in ("killed", "timeout")
        invalid = r["status"] == "invalid"
        row = {"id": r["id"], "operator": m.get("operator"), "description": m.get("description"),
               "file": m.get("file"), "line": m.get("line"), "code": m.get("code"), "status": r["status"],
               "detected": detected, "failing_tests": r.get("failing_tests", []), "summary": r.get("summary", "")}
        rows.append(row)
        if invalid:
            continue
        if detected:
            killed += 1
        else:
            surviving.append(row)
    total = len([r for r in rows if r["status"] != "invalid"])
    return {"killed": killed, "total": total, "score": round(killed / total, 3) if total else 0.0,
            "surviving": surviving, "mutants": rows}
