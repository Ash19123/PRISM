"""AST-anchored source edits. Every helper fails loudly when its anchor is missing."""
from __future__ import annotations

import ast
import textwrap


class AnchorError(ValueError):
    pass


def _find(source: str, qualname: str) -> ast.AST:
    node: ast.AST = ast.parse(source)
    for part in qualname.split("."):
        matches = [n for n in getattr(node, "body", [])
                   if isinstance(n, (ast.ClassDef, ast.FunctionDef)) and n.name == part]
        if not matches:
            raise AnchorError(f"{qualname}: {part!r} not found")
        node = matches[-1]  # the last definition wins (skips @overload stubs)
    return node


def _lines(source: str) -> list[str]:
    return source.splitlines(keepends=True)


def _block(code: str, indent: int) -> str:
    return textwrap.indent(textwrap.dedent(code).strip("\n") + "\n", " " * indent)


def add_parameter(source: str, qualname: str, declaration: str) -> str:
    """Add `declaration` (e.g. 'x: int | None = None') to a function signature."""
    node = _find(source, qualname)
    lines = _lines(source)
    start = sum(len(x) for x in lines[: node.lineno - 1])
    open_at = source.index("(", source.index(f"def {node.name}", start))
    depth = 0
    for close_at in range(open_at, len(source)):
        depth += {"(": 1, "[": 1, "{": 1, ")": -1, "]": -1, "}": -1}.get(source[close_at], 0)
        if depth == 0:
            break
    else:
        raise AnchorError(f"{qualname}: unterminated signature")
    inner = source[open_at + 1: close_at]
    pad = " " * (node.col_offset + 4)
    tail = ""
    if node.args.kwarg is not None:
        cut = inner.rindex("**" + node.args.kwarg.arg)
        inner, tail = inner[:cut], f"{pad}{inner[cut:].strip().rstrip(',')},\n"
    head = inner.strip().rstrip(",")
    new_inner = f"\n{pad}{head},\n{pad}{declaration},\n{tail}{' ' * node.col_offset}"
    return source[: open_at + 1] + new_inner + source[close_at:]


def _statement(source: str, qualname: str, startswith: str) -> ast.stmt:
    func = _find(source, qualname)
    lines = _lines(source)
    found = [n for n in ast.walk(func) if isinstance(n, ast.stmt) and n is not func
             and lines[n.lineno - 1].strip().startswith(startswith)]
    if not found:
        raise AnchorError(f"{qualname}: no statement starting with {startswith!r}")
    return min(found, key=lambda n: n.lineno)


def insert_after(source: str, qualname: str, startswith: str, code: str) -> str:
    stmt = _statement(source, qualname, startswith)
    lines = _lines(source)
    lines.insert(stmt.end_lineno, _block(code, stmt.col_offset))
    return "".join(lines)


def insert_before(source: str, qualname: str, startswith: str, code: str) -> str:
    stmt = _statement(source, qualname, startswith)
    lines = _lines(source)
    lines.insert(stmt.lineno - 1, _block(code, stmt.col_offset))
    return "".join(lines)


def replace_statement(source: str, qualname: str, startswith: str, code: str) -> str:
    stmt = _statement(source, qualname, startswith)
    lines = _lines(source)
    lines[stmt.lineno - 1: stmt.end_lineno] = [_block(code, stmt.col_offset)]
    return "".join(lines)


def add_method(source: str, class_name: str, code: str) -> str:
    node = _find(source, class_name)
    lines = _lines(source)
    lines.insert(node.end_lineno, "\n" + _block(code, node.col_offset + 4))
    return "".join(lines)
