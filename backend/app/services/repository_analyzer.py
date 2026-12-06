"""Static repository analysis using the Python AST.

Everything produced here is an *observed fact* about the pinned commit (file paths,
line numbers, signatures, docstrings). Facts carry `origin: "observed"`; any model
generated interpretation is stored elsewhere and labelled `origin: "llm"`.
"""
from __future__ import annotations

import ast
import re
import tomllib
from pathlib import Path

PARAM_RE = re.compile(r"^\s*:param\s+(?:[\w\[\], .|]+\s+)?(\w+):\s*(.*?)(?=^\s*:|^\s*\.\. |\Z)", re.S | re.M)
SKIP_DIRS = {".git", "node_modules", "__pycache__", ".venv", ".tox", ".mypy_cache", "build", "dist"}


def _unparse(node: ast.AST | None) -> str | None:
    if node is None:
        return None
    try:
        return ast.unparse(node)
    except Exception:
        return None


def _doc_summary(doc: str | None) -> str:
    if not doc:
        return ""
    first = doc.strip().split("\n\n", 1)[0]
    return " ".join(first.split())[:400]


def _param_docs(doc: str | None) -> dict[str, str]:
    out: dict[str, str] = {}
    if not doc:
        return out
    for m in PARAM_RE.finditer(doc):
        out[m.group(1)] = " ".join(m.group(2).split())
    return out


def _args(fn: ast.FunctionDef | ast.AsyncFunctionDef) -> list[dict]:
    a = fn.args
    params: list[dict] = []
    pos = [*a.posonlyargs, *a.args]
    defaults = [None] * (len(pos) - len(a.defaults)) + list(a.defaults)
    for arg, d in zip(pos, defaults):
        params.append({"name": arg.arg, "kind": "positional", "default": _unparse(d),
                       "annotation": _unparse(arg.annotation)})
    if a.vararg:
        params.append({"name": a.vararg.arg, "kind": "var_positional", "default": None,
                       "annotation": _unparse(a.vararg.annotation)})
    for arg, d in zip(a.kwonlyargs, a.kw_defaults):
        params.append({"name": arg.arg, "kind": "keyword_only", "default": _unparse(d),
                       "annotation": _unparse(arg.annotation)})
    if a.kwarg:
        params.append({"name": a.kwarg.arg, "kind": "var_keyword", "default": None,
                       "annotation": _unparse(a.kwarg.annotation)})
    return params


def _signature(fn: ast.FunctionDef | ast.AsyncFunctionDef) -> str:
    try:
        sig = f"({ast.unparse(fn.args)})"
        if fn.returns is not None:
            sig += f" -> {ast.unparse(fn.returns)}"
        return sig
    except Exception:
        return "(...)"


def _raises(node: ast.AST) -> list[str]:
    found: list[str] = []
    for n in ast.walk(node):
        if isinstance(n, ast.Raise) and n.exc is not None:
            exc = n.exc.func if isinstance(n.exc, ast.Call) else n.exc
            name = _unparse(exc)
            if name and name not in found:
                found.append(name)
    return found


def _self_attrs(cls: ast.ClassDef) -> list[str]:
    attrs: list[str] = []
    for n in ast.walk(cls):
        targets = []
        if isinstance(n, ast.Assign):
            targets = n.targets
        elif isinstance(n, (ast.AnnAssign, ast.AugAssign)):
            targets = [n.target]
        for t in targets:
            if isinstance(t, ast.Attribute) and isinstance(t.value, ast.Name) and t.value.id == "self":
                if t.attr not in attrs:
                    attrs.append(t.attr)
    for n in cls.body:
        if isinstance(n, ast.AnnAssign) and isinstance(n.target, ast.Name) and n.target.id not in attrs:
            attrs.append(n.target.id)
        elif isinstance(n, ast.Assign):
            for t in n.targets:
                if isinstance(t, ast.Name) and t.id not in attrs:
                    attrs.append(t.id)
    return attrs


def _module_name(path: Path, root: Path) -> str:
    rel = path.relative_to(root / "src") if (root / "src") in path.parents else path.relative_to(root)
    parts = list(rel.with_suffix("").parts)
    if parts and parts[-1] == "__init__":
        parts.pop()
    return ".".join(parts)


def analyze_module(path: Path, root: Path) -> tuple[dict, list[dict]]:
    text = path.read_text(encoding="utf-8")
    tree = ast.parse(text)
    modname = _module_name(path, root)
    rel = path.relative_to(root).as_posix()
    mod_doc = ast.get_docstring(tree)
    symbols: list[dict] = []
    imports: set[str] = set()
    for n in ast.walk(tree):
        if isinstance(n, ast.Import):
            imports.update(a.name.split(".")[0] for a in n.names)
        elif isinstance(n, ast.ImportFrom) and n.level == 0 and n.module:
            imports.add(n.module.split(".")[0])

    def fn_symbol(fn, parent: str | None) -> dict:
        qual = f"{modname}.{parent}.{fn.name}" if parent else f"{modname}.{fn.name}"
        doc = ast.get_docstring(fn)
        return {
            "id": qual, "name": fn.name, "kind": "method" if parent else "function", "module": modname,
            "path": rel, "line": fn.lineno, "end_line": fn.end_lineno, "parent": parent,
            "signature": _signature(fn), "params": _args(fn),
            "decorators": [_unparse(d) for d in fn.decorator_list],
            "doc": doc or "", "doc_summary": _doc_summary(doc), "param_docs": _param_docs(doc),
            "raises": _raises(fn), "is_public": not fn.name.startswith("_") or fn.name == "__init__",
            "origin": "observed",
        }

    classes, functions = [], []
    for node in tree.body:
        if isinstance(node, ast.ClassDef):
            doc = ast.get_docstring(node)
            qual = f"{modname}.{node.name}"
            init = next((b for b in node.body if isinstance(b, ast.FunctionDef) and b.name == "__init__"), None)
            sym = {
                "id": qual, "name": node.name, "kind": "class", "module": modname, "path": rel,
                "line": node.lineno, "end_line": node.end_lineno, "parent": None,
                "bases": [_unparse(b) for b in node.bases], "attrs": _self_attrs(node),
                "signature": _signature(init) if init else "()", "params": _args(init) if init else [],
                "decorators": [_unparse(d) for d in node.decorator_list],
                "doc": doc or "", "doc_summary": _doc_summary(doc),
                "param_docs": _param_docs(doc), "raises": _raises(node),
                "methods": [b.name for b in node.body if isinstance(b, (ast.FunctionDef, ast.AsyncFunctionDef))],
                "is_public": not node.name.startswith("_"), "origin": "observed",
            }
            symbols.append(sym)
            classes.append(node.name)
            for b in node.body:
                if isinstance(b, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    symbols.append(fn_symbol(b, node.name))
        elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            symbols.append(fn_symbol(node, None))
            functions.append(node.name)
        elif isinstance(node, (ast.Assign, ast.AnnAssign)):
            targets = node.targets if isinstance(node, ast.Assign) else [node.target]
            for t in targets:
                if isinstance(t, ast.Name) and (t.id.isupper() or isinstance(node, ast.AnnAssign)):
                    symbols.append({
                        "id": f"{modname}.{t.id}", "name": t.id, "kind": "constant", "module": modname,
                        "path": rel, "line": node.lineno, "end_line": node.end_lineno, "parent": None,
                        "signature": "", "params": [], "decorators": [], "doc": "", "doc_summary": "",
                        "param_docs": {}, "raises": [], "is_public": not t.id.startswith("_"),
                        "value": (_unparse(node.value) or "")[:120], "origin": "observed",
                    })
    module = {
        "module": modname, "path": rel, "loc": len(text.splitlines()), "doc_summary": _doc_summary(mod_doc),
        "classes": classes, "functions": functions, "imports": sorted(imports),
        "is_public": not any(p.startswith("_") for p in modname.split(".")[1:]), "origin": "observed",
    }
    return module, symbols


def _exports(init_path: Path) -> list[str]:
    tree = ast.parse(init_path.read_text(encoding="utf-8"))
    names: list[str] = []
    for n in tree.body:
        if isinstance(n, ast.ImportFrom):
            for a in n.names:
                names.append(a.asname or a.name)
    return sorted(set(names))


def analyze_tests(tests_dir: Path, root: Path, symbol_names: set[str]) -> dict:
    files = []
    total = 0
    referenced: dict[str, int] = {}
    for p in sorted(tests_dir.rglob("test_*.py")):
        try:
            tree = ast.parse(p.read_text(encoding="utf-8"))
        except SyntaxError:
            continue
        names = [n.name for n in ast.walk(tree) if isinstance(n, ast.FunctionDef) and n.name.startswith("test")]
        used = {n.id for n in ast.walk(tree) if isinstance(n, ast.Name)} | \
               {n.attr for n in ast.walk(tree) if isinstance(n, ast.Attribute)}
        hit = sorted(used & symbol_names)
        for h in hit:
            referenced[h] = referenced.get(h, 0) + 1
        total += len(names)
        files.append({"path": p.relative_to(root).as_posix(), "test_functions": len(names),
                      "loc": len(p.read_text(encoding="utf-8").splitlines()),
                      "test_names": names, "referenced_symbols": hit[:40]})
    return {"files": files, "total_test_functions": total, "file_count": len(files),
            "symbol_reference_counts": referenced,
            "coverage_note": "Static symbol-reference coverage (names used by test modules). "
                             "Line coverage is not measured: the validation image has no coverage tooling "
                             "and containers run without network access."}


def analyze_dependencies(root: Path, modules: list[dict]) -> dict:
    py = tomllib.loads((root / "pyproject.toml").read_text(encoding="utf-8"))
    proj = py.get("project", {})
    stdlib = set(__import__("sys").stdlib_module_names)
    imported = sorted({i for m in modules for i in m["imports"]})
    return {
        "requires_python": proj.get("requires-python"), "runtime_dependencies": proj.get("dependencies", []),
        "optional_dependencies": proj.get("optional-dependencies", {}),
        "dependency_groups": {k: [str(x) for x in v] for k, v in py.get("dependency-groups", {}).items()},
        "license": proj.get("license"), "version": proj.get("version"),
        "stdlib_imports": [i for i in imported if i in stdlib],
        "third_party_imports": [i for i in imported if i not in stdlib and i != "click"],
        "origin": "observed",
    }


def analyze_docs(docs_dir: Path, root: Path) -> list[dict]:
    out = []
    for p in sorted(docs_dir.rglob("*.md")):
        text = p.read_text(encoding="utf-8", errors="replace")
        heads = re.findall(r"^#{1,3}\s+(.+)$", text, re.M)
        out.append({"path": p.relative_to(root).as_posix(), "title": heads[0] if heads else p.stem,
                    "headings": heads[:25], "loc": len(text.splitlines())})
    return out


def directory_tree(root: Path, max_depth: int = 2) -> list[dict]:
    def walk(d: Path, depth: int) -> list[dict]:
        entries = []
        for p in sorted(d.iterdir(), key=lambda x: (x.is_file(), x.name.lower())):
            if p.name in SKIP_DIRS or p.name.startswith(".git"):
                continue
            if p.is_dir():
                files = sum(1 for _ in p.rglob("*") if _.is_file())
                node = {"name": p.name, "type": "dir", "files": files}
                if depth < max_depth:
                    node["children"] = walk(p, depth + 1)
                entries.append(node)
            else:
                entries.append({"name": p.name, "type": "file", "size": p.stat().st_size})
        return entries
    return walk(root, 1)


def analyze_repository(root: Path, repo: dict, sha: str) -> dict:
    src = root / repo["package_dir"]
    modules, symbols = [], []
    for p in sorted(src.glob("*.py")):
        m, s = analyze_module(p, root)
        modules.append(m)
        symbols.extend(s)
    exports = _exports(src / "__init__.py")
    exported = set(exports)
    for s in symbols:
        s["exported"] = s["parent"] is None and s["name"] in exported
    tests = analyze_tests(root / "tests", root, {s["name"] for s in symbols if s["kind"] in ("class", "function")})
    deps = analyze_dependencies(root, modules)
    docs = analyze_docs(root / "docs", root)
    overview = {
        "repository": repo["url"], "slug": repo["slug"], "sha": sha, "ref": repo["pinned_ref"],
        "license": repo["license"], "language": repo["language"],
        "python_modules": len(modules), "source_loc": sum(m["loc"] for m in modules),
        "classes": sum(1 for s in symbols if s["kind"] == "class"),
        "functions": sum(1 for s in symbols if s["kind"] == "function"),
        "methods": sum(1 for s in symbols if s["kind"] == "method"),
        "public_api_names": len(exports), "test_files": tests["file_count"],
        "test_functions": tests["total_test_functions"], "doc_files": len(docs),
        "origin": "observed",
    }
    return {"overview": overview, "directory": directory_tree(root), "modules": modules, "symbols": symbols,
            "public_api": exports, "tests": tests, "dependencies": deps, "docs": docs}


def find_symbol(analysis: dict, symbol_id: str) -> dict | None:
    for s in analysis["symbols"]:
        if s["id"] == symbol_id:
            return s
    return None
