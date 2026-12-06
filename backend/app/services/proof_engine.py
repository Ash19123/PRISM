"""Proof validation: Docker-isolated baseline/oracle/mutation runs and certificate assembly."""
from __future__ import annotations

import json
import re
import shutil
import time
from datetime import datetime, timezone
from pathlib import Path

from ..core.config import settings
from ..models.certificate import ProofCertificate, seal, sha256_hex
from . import execution_engine as ee

MARK_B, MARK_E = "PRISM_RESULT_BEGIN", "PRISM_RESULT_END"


def parse_runner(res: ee.ExecResult) -> dict:
    m = re.search(rf"{MARK_B}\s*(.*?)\s*{MARK_E}", res.stdout, re.S)
    if not m:
        return {"error": "runner produced no result", "returncode": res.returncode,
                "timed_out": res.timed_out, "tail": res.tail(3000)}
    return json.loads(m.group(1))


def _prepare(workdir: Path, patch: str | None, tests: dict[str, str] | None, mutants: list | None = None) -> Path:
    if workdir.exists():
        shutil.rmtree(workdir, ignore_errors=True)
    (workdir / "tests").mkdir(parents=True)
    if patch is not None:
        (workdir / "patch.diff").write_bytes(patch.encode("utf-8"))
    for name, text in (tests or {}).items():
        (workdir / "tests" / name).write_bytes(text.encode("utf-8"))
    if mutants is not None:
        (workdir / "mutants.json").write_text(json.dumps(mutants), encoding="utf-8")
    return workdir


def _run(mode: str, repo: dict, workdir: Path, timeout: int) -> dict:
    res = ee.run_in_container(
        ee.image_tag(repo), ["python", "/runner/runner.py", mode, repo["pinned_sha"], str(timeout)],
        mounts={settings.container_scripts_dir: "/runner", workdir: "/work"}, timeout=timeout * 3 + 60)
    out = parse_runner(res)
    out["container_duration_s"] = round(res.duration_s, 1)
    out["network"] = "none"
    return out


def run_baseline(repo: dict, run_dir: Path) -> dict:
    wd = _prepare(run_dir / "baseline", None, None)
    return _run("baseline", repo, wd, settings.test_timeout)


def summarize(outcomes: dict[str, str]) -> dict:
    c = {"PASSED": 0, "FAILED": 0, "ERROR": 0}
    for v in outcomes.values():
        c[v] = c.get(v, 0) + 1
    return {"passed": c["PASSED"], "failed": c["FAILED"], "errors": c["ERROR"], "total": len(outcomes)}


def run_proof(repo: dict, cand: dict, patch: str, tests: dict[str, str], run_dir: Path) -> dict:
    """Untouched baseline vs. baseline+reference patch, both with the feature tests installed."""
    wd = _prepare(run_dir / f"proof-{cand['slug']}", patch, tests)
    raw = _run("proof", repo, wd, settings.test_timeout)
    if "oracle" not in raw or "baseline" not in raw:
        return {"status": "failed", "problems": ["validation container did not complete: " + json.dumps(raw)[:600]], "raw": raw}

    feature_files = {f"tests/{n}::" for n in raw.get("feature_test_files", [])}
    is_feature = lambda tid: any(tid.startswith(p) for p in feature_files)  # noqa: E731
    base, orc = raw["baseline"]["outcomes"], raw["oracle"]["outcomes"]

    feature_ids = sorted(t for t in orc if is_feature(t))
    feature_oracle_pass = [t for t in feature_ids if orc[t] == "PASSED"]
    feature_baseline_pass = [t for t in feature_ids if base.get(t) == "PASSED"]
    feature_baseline_fail = [t for t in feature_ids if base.get(t) in ("FAILED", "ERROR", None)]
    regress_base = sorted(t for t, v in base.items() if v == "PASSED" and not is_feature(t))
    regressions = [t for t in regress_base if orc.get(t) != "PASSED"]
    p2p = [t for t in regress_base if orc.get(t) == "PASSED"]
    f2p = [t for t in feature_oracle_pass if base.get(t) != "PASSED"]

    problems = []
    if not raw["integrity"]["head_matches_pin"] or not raw["integrity"]["worktree_clean"]:
        problems.append(f"container baseline integrity failed: {raw['integrity']}")
    if not raw.get("patch_check", {}).get("ok"):
        problems.append("reference patch does not apply cleanly to the baseline: " + raw.get("patch_check", {}).get("stderr", ""))
    if not feature_ids:
        problems.append("no feature tests were collected")
    if len(feature_oracle_pass) != len(feature_ids):
        problems.append(f"{len(feature_ids) - len(feature_oracle_pass)} feature test(s) fail with the reference patch applied")
    if feature_baseline_pass:
        kind = "all" if len(feature_baseline_pass) == len(feature_ids) else "some"
        problems.append(f"{kind} feature tests ({len(feature_baseline_pass)}/{len(feature_ids)}) already PASS on the untouched "
                        f"baseline - the behaviour is not new: {feature_baseline_pass[:4]}")
    if regressions:
        problems.append(f"{len(regressions)} regression(s) after the reference patch: {regressions[:4]}")
    return {
        "status": "failed" if problems else "passed", "problems": problems,
        "integrity": raw["integrity"], "patch_check": raw.get("patch_check"), "patch_apply": raw.get("patch_apply"),
        "diffstat": raw.get("diffstat"),
        "baseline": {**summarize(base), "feature_failed": len(feature_baseline_fail), "feature_passed": len(feature_baseline_pass),
                     "summary": raw["baseline"]["summary"], "duration_s": raw["baseline"]["duration_s"]},
        "oracle": {**summarize(orc), "feature_passed": len(feature_oracle_pass), "summary": raw["oracle"]["summary"],
                   "duration_s": raw["oracle"]["duration_s"]},
        "fail_to_pass": f2p, "pass_to_pass": p2p, "regressions": regressions,
        "feature_test_count": len(feature_ids), "container": {"network": "none", "memory": settings.container_memory,
                                                              "cpus": settings.container_cpus,
                                                              "duration_s": raw.get("container_duration_s")},
    }


def run_mutation(repo: dict, cand: dict, patch: str, tests: dict[str, str], mutants: list[dict], run_dir: Path) -> dict:
    from . import mutation_engine as me
    wd = _prepare(run_dir / f"mutate-{cand['slug']}", patch, tests, mutants)
    raw = _run("mutate", repo, wd, settings.mutant_timeout)
    if "results" not in raw:
        return {"status": "failed", "problems": ["mutation container did not complete: " + json.dumps(raw)[:600]], "raw": raw}
    control_ok = raw["control"]["returncode"] == 0
    sc = me.score(raw["results"], mutants)
    problems = []
    if not control_ok:
        problems.append("control run (feature tests on the unmutated patched tree) failed")
    if sc["total"] < settings.min_mutants:
        problems.append(f"only {sc['total']} valid mutants (< {settings.min_mutants})")
    if sc["score"] < settings.min_mutation_score:
        problems.append(f"mutation score {sc['score']:.0%} < required {settings.min_mutation_score:.0%}")
    return {"status": "failed" if problems else "passed", "problems": problems, "control_ok": control_ok,
            "threshold": settings.min_mutation_score, **sc,
            "container": {"network": "none", "duration_s": raw.get("container_duration_s")}}


# ------------------------------------------------------------ certificate ------
def _digest_dir(path: Path) -> dict[str, str]:
    return {p.relative_to(path).as_posix(): sha256_hex(p.read_bytes()) for p in sorted(path.rglob("*")) if p.is_file()}


def build_certificate(*, task_id: str, task_name: str, repo: dict, cand: dict, checks: dict, task_dir: Path,
                      harbor_ver: str | None) -> dict:
    """Assemble the certificate from *recorded* check results. Missing evidence stays `not_run`."""
    prov, nov, div = checks.get("provenance"), checks.get("novelty"), checks.get("diversity")
    proof, mut = checks.get("proof"), checks.get("mutation")
    hb, ho = checks.get("harbor_baseline"), checks.get("harbor_oracle")
    impl, tst = checks.get("implementation"), checks.get("tests")

    def st(ok: bool | None) -> str:
        return "not_run" if ok is None else ("passed" if ok else "failed")

    prov_ok = None
    if prov and proof and impl:
        prov_ok = prov["status"] == "passed" and impl["status"] == "passed" and proof["integrity"]["head_matches_pin"] \
            and proof["integrity"]["worktree_clean"] and proof["patch_check"]["ok"]
    nov_ok = None
    nov_evidence: list[str] = []
    if nov and proof:
        feat = proof["feature_test_count"]
        nov_ok = nov["status"] == "passed" and proof["baseline"]["feature_passed"] == 0 and feat > 0
        nov_evidence = [
            f"static overlap analysis: {len(nov['source_overlap'])} existing public API units state the capability, "
            f"{len(nov['api_collisions'])} API collisions",
            f"docs paragraphs mentioning the concept (informational): {nov['docs_overlap_count']}",
            f"nearest existing APIs: " + ", ".join(f"{n['symbol']} ({n['score']})" for n in nov["nearest_apis"][:3]),
            f"behavioural check: {proof['baseline']['feature_failed']}/{feat} feature tests FAIL on the untouched baseline",
        ]
    reg = None
    if proof:
        reg = {"baseline_passing": proof["baseline"]["passed"] - proof["baseline"]["feature_passed"],
               "oracle_passing": len(proof["pass_to_pass"]), "regressions": proof["regressions"]}

    def harbor(h, expected):
        if not h:
            return {"status": "not_run", "reward": None, "expected_reward": expected}
        ok = h["reward"] == expected and h.get("returncode") == 0
        detail = {k: h.get(k) for k in ("duration_s", "trial", "grading", "out_dir", "evidence_dir") if k in h}
        return {"status": st(ok), "reward": h["reward"], "expected_reward": expected, "command": h["command"],
                "detail": detail}

    cert = {
        "task_id": task_id, "task_name": f"prism/{task_name}", "repository": repo["slug"],
        "repository_url": repo["url"], "base_commit": repo["pinned_sha"], "base_ref": repo["pinned_ref"],
        "license": repo["license"], "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "harbor_version": harbor_ver,
        "provenance": {"status": st(prov_ok), "files": (prov or {}).get("files", []), "symbols": (prov or {}).get("symbols", []),
                       "git": (proof or {}).get("integrity", {}), "patch": {k: (impl or {}).get(k) for k in
                                                                            ("files", "additions", "deletions", "problems")}},
        "novelty": {"status": st(nov_ok), "evidence": nov_evidence,
                    "details": {"candidate_description": cand["capability"], "existing_apis": (nov or {}).get("nearest_apis", []),
                                "reasons": (nov or {}).get("reasons", [])}},
        "baseline": harbor(hb, 0.0), "oracle": harbor(ho, 1.0),
        "regression": {"status": st(None if reg is None else (not reg["regressions"] and reg["oracle_passing"] > 0)),
                       **(reg or {})},
        "mutation": ({"status": st(mut["status"] == "passed"), "killed": mut["killed"], "total": mut["total"],
                      "score": mut["score"], "threshold": mut["threshold"], "surviving": mut["surviving"],
                      "mutants": mut["mutants"]} if mut else {"status": "not_run"}),
        "diversity": ({"status": st(div["status"] == "passed"), "evidence": div.get("evidence", []),
                       "comparisons": div.get("compared_with", [])} if div else {"status": "not_run"}),
        "feature_tests": {"fail_to_pass": len((proof or {}).get("fail_to_pass", [])),
                          "pass_to_pass": len((proof or {}).get("pass_to_pass", [])),
                          "criteria_coverage": (tst or {}).get("criteria_coverage", {})},
        "artifacts": {"task_dir": task_dir.relative_to(settings.root).as_posix(),
                      "package_file_digests": _digest_dir(task_dir)},
        "integrity": {"patch_sha256": sha256_hex((checks.get("patch_text") or "").encode()), "note":
                      "Digests bind this certificate to the exact package files that were validated."},
    }
    validated = ProofCertificate.model_validate(cert).model_dump()
    return seal(validated)
