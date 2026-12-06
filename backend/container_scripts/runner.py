#!/usr/bin/env python
"""In-container runner for PRISM validation (baseline | proof | mutate).

Executed *inside* the validation container (no network, resource limited). Inputs are
mounted read-only under /work. Emits one JSON document between PRISM_RESULT markers.
"""
import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path

REPO = Path("/app/repo")
WORK = Path("/work")
OUTCOME = re.compile(r"^(PASSED|FAILED|ERROR) (.+?)(?: - .*)?\s*$")
RANK = {"PASSED": 0, "FAILED": 1, "ERROR": 1}


def sh(args, timeout=600, **kw):
    return subprocess.run(args, cwd=str(REPO), capture_output=True, text=True, timeout=timeout, **kw)


def pytest(targets, timeout, extra=()):
    start = time.time()
    try:
        p = sh([sys.executable, "-m", "pytest", "-p", "no:cacheprovider", "-p", "no:randomly", "--tb=short",
                "-q", "-rA", *extra, *targets], timeout=timeout)
        out, rc, to = p.stdout + p.stderr, p.returncode, False
    except subprocess.TimeoutExpired as e:
        out = ((e.stdout or b"").decode("utf-8", "replace") if isinstance(e.stdout, bytes) else (e.stdout or ""))
        rc, to = 124, True
    outcomes = {}
    for line in out.splitlines():
        m = OUTCOME.match(line)
        if m:
            prev = outcomes.get(m.group(2))
            if prev is None or RANK[m.group(1)] > RANK[prev]:
                outcomes[m.group(2)] = m.group(1)
    summary = next((l for l in reversed(out.splitlines()) if re.search(r"\d+ (passed|failed|error)", l)), "")
    return {"returncode": rc, "timed_out": to, "duration_s": round(time.time() - start, 2),
            "outcomes": outcomes, "summary": summary.strip(), "tail": out[-3500:]}


def integrity(expected_sha):
    head = sh(["git", "rev-parse", "HEAD"]).stdout.strip()
    status = sh(["git", "status", "--porcelain", "--untracked-files=all"]).stdout.strip()
    return {"head": head, "expected": expected_sha, "head_matches_pin": head == expected_sha,
            "worktree_clean": status == "", "dirty": status.splitlines()[:10]}


def install_tests():
    names = []
    for f in sorted((WORK / "tests").glob("test_prism_*.py")):
        (REPO / "tests" / f.name).write_bytes(f.read_bytes())
        names.append(f.name)
    return names


def mode_baseline(sha, timeout):
    res = {"integrity": integrity(sha)}
    res["tests"] = pytest(["tests"], timeout)
    res["python"] = sys.version.split()[0]
    pv = sh([sys.executable, "-m", "pytest", "--version"])
    res["pytest"] = (pv.stdout + pv.stderr).strip()
    return res


def mode_proof(sha, timeout):
    res = {"integrity": integrity(sha)}
    names = install_tests()
    res["feature_test_files"] = names
    res["baseline"] = pytest(["tests"], timeout)
    patch = WORK / "patch.diff"
    chk = sh(["git", "apply", "--check", "--whitespace=nowarn", str(patch)])
    res["patch_check"] = {"ok": chk.returncode == 0, "stderr": chk.stderr.strip()[:1000]}
    if chk.returncode == 0:
        ap = sh(["git", "apply", "--whitespace=nowarn", str(patch)])
        res["patch_apply"] = {"ok": ap.returncode == 0, "stderr": ap.stderr.strip()[:1000]}
        if ap.returncode == 0:
            res["oracle"] = pytest(["tests"], timeout)
            res["diffstat"] = sh(["git", "diff", "--stat"]).stdout.strip()
    return res


def mode_mutate(sha, timeout):
    res = {"integrity": integrity(sha)}
    names = install_tests()
    ap = sh(["git", "apply", "--whitespace=nowarn", str(WORK / "patch.diff")])
    res["patch_apply"] = {"ok": ap.returncode == 0, "stderr": ap.stderr.strip()[:500]}
    if ap.returncode != 0:
        return res
    targets = [f"tests/{n}" for n in names]
    res["control"] = pytest(targets, timeout)
    mutants = json.loads((WORK / "mutants.json").read_text(encoding="utf-8"))
    out = []
    for m in mutants:
        path = REPO / m["file"]
        original_bytes = path.read_bytes()
        seg = original_bytes[m["start"]:m["end"]]
        if seg.decode("utf-8", "replace") != m["original"]:
            out.append({"id": m["id"], "status": "invalid", "detail": "source segment mismatch"})
            continue
        mutated = original_bytes[:m["start"]] + m["replacement"].encode("utf-8") + original_bytes[m["end"]:]
        path.write_bytes(mutated)
        try:
            r = pytest(targets, timeout, extra=("-x",))
        finally:
            path.write_bytes(original_bytes)
        failed = [k for k, v in r["outcomes"].items() if v in ("FAILED", "ERROR")]
        if r["timed_out"]:
            status = "timeout"
        elif r["returncode"] != 0:
            status = "killed"
        else:
            status = "survived"
        out.append({"id": m["id"], "status": status, "returncode": r["returncode"],
                    "duration_s": r["duration_s"], "failing_tests": failed[:5], "summary": r["summary"]})
    res["results"] = out
    return res


if __name__ == "__main__":
    mode, sha, timeout = sys.argv[1], sys.argv[2], int(sys.argv[3])
    result = {"baseline": mode_baseline, "proof": mode_proof, "mutate": mode_mutate}[mode](sha, timeout)
    print("PRISM_RESULT_BEGIN")
    print(json.dumps(result))
    print("PRISM_RESULT_END")
