import json
import re
import shutil
import tempfile
from pathlib import Path

import pytest

from app.core.config import get_repository
from app.models.certificate import ProofCertificate, seal, verify_seal
from app.services import (diversity_engine, git_service, harbor_exporter, mutation_engine,
                          novelty_checker, test_generator, text_utils)
from app.services.feature_generator import change_type_gate

REPO = get_repository("pallets/click")


# ---- configuration / baseline integrity -------------------------------------------------
def test_pinned_sha_is_full_40_hex():
    assert re.fullmatch(r"[0-9a-f]{40}", REPO["pinned_sha"])


def test_only_permitted_repository():
    with pytest.raises(Exception):
        get_repository("someone/else")


@pytest.mark.integration
def test_baseline_integrity(clone):
    info = git_service.verify_baseline(clone, REPO["pinned_sha"])
    assert info["head"] == REPO["pinned_sha"]


# ---- candidate library -------------------------------------------------------------------
def test_library_has_required_fields(candidates):
    assert len(candidates) >= 8
    for c in candidates:
        for k in ("slug", "title", "category", "affected_symbols", "affected_files", "acceptance_criteria"):
            assert k in c, (c.get("slug"), k)
        assert c["source"]["kind"] == "library"


def test_change_type_gate_rejects_bugfixes_and_accepts_features(by_slug):
    assert change_type_gate(by_slug["group-aliases"])["status"] == "passed"
    bug = dict(by_slug["group-aliases"], change_type="bugfix", title="Fix crash when aliasing")
    assert change_type_gate(bug)["status"] == "rejected"


# ---- text utils ---------------------------------------------------------------------------
def test_stemmer_and_jaccard():
    assert text_utils.stem("aliases") == text_utils.stem("alias") or text_utils.stem("aliases").startswith("alia")
    assert text_utils.jaccard({"a", "b"}, {"b", "c"}) == pytest.approx(1 / 3)
    assert text_utils.jaccard(set(), set()) == 0.0


# ---- diversity ----------------------------------------------------------------------------
def test_diversity_flags_identical_and_accepts_distinct(by_slug):
    a = by_slug["group-aliases"]
    dup = dict(a, slug="group-aliases-copy")
    res = diversity_engine.compare(a, dup, 1.0)
    assert res["verdict"] == "duplicate" and res["reasons"]
    other = diversity_engine.compare(a, by_slug["duration-param-type"], 0.05)
    assert other["verdict"] != "duplicate"


def test_diversity_analyse_greedy(by_slug):
    cands = [by_slug["group-aliases"], dict(by_slug["group-aliases"], slug="dup"), by_slug["duration-param-type"]]
    out = diversity_engine.analyse(cands, [c["slug"] for c in cands])
    assert out["decisions"]["group-aliases"]["status"] == "passed"
    assert out["decisions"]["dup"]["status"] == "rejected"
    assert out["decisions"]["duration-param-type"]["status"] == "passed"


# ---- patch handling -----------------------------------------------------------------------
@pytest.mark.integration
def test_reference_patches_apply_and_touch_declared_files_only(clone, candidates):
    for c in candidates:
        p = c["bundle"]["patch_path"]
        if not p:
            continue
        text = Path(p).read_text(encoding="utf-8")
        tmp = Path(tempfile.mkdtemp())
        try:
            wt = git_service.export_worktree(clone, REPO["pinned_sha"], tmp / "wt")
            ok, msg = git_service.check_patch(wt, text)
            assert ok, (c["slug"], msg)
            assert set(git_service.patch_files(text)) <= set(c["affected_files"]), c["slug"]
            assert not any(f.startswith("tests/") for f in git_service.patch_files(text))
        finally:
            git_service.remove_tree(tmp)


def test_patch_added_ranges():
    patch = "diff --git a/x.py b/x.py\n--- a/x.py\n+++ b/x.py\n@@ -1,2 +1,4 @@\n a\n+b\n+c\n d\n"
    assert git_service.patch_added_ranges(patch)["x.py"] == [(2, 3)]


# ---- tests validation --------------------------------------------------------------------
def test_feature_tests_cover_every_acceptance_criterion(candidates):
    for c in candidates:
        files = {Path(p).name: Path(p).read_text(encoding="utf-8") for p in c["bundle"]["test_paths"]}
        if not files:
            continue
        r = test_generator.validate_tests(c, files)
        assert r["status"] == "passed", (c["slug"], r["problems"])


def test_test_validation_rejects_missing_files(by_slug):
    assert test_generator.validate_tests(by_slug["group-aliases"], {})["status"] == "failed"


# ---- mutation ------------------------------------------------------------------------------
def test_mutation_generation_only_in_added_lines(tmp_path):
    (tmp_path / "m.py").write_text("def f(x):\n    if x > 1:\n        return x + 1\n    return 0\n\n\ndef g(y):\n    return y > 2\n")
    out = mutation_engine.generate(tmp_path, {"m.py": [(1, 4)]})
    assert out["mutants"] and all(m["line"] <= 4 for m in out["mutants"])
    assert all("code" in m for m in out["mutants"])


def test_mutation_score_math():
    mutants = [{"id": i} for i in range(4)]
    results = [{"id": 0, "status": "killed"}, {"id": 1, "status": "survived"},
               {"id": 2, "status": "timeout"}, {"id": 3, "status": "invalid"}]
    s = mutation_engine.score(results, mutants)
    assert (s["killed"], s["total"]) == (2, 3) and len(s["surviving"]) == 1


# ---- certificates --------------------------------------------------------------------------
def _check(status):
    return {"status": status}


def _cert(**over):
    base = dict(task_id="PRISM-X", task_name="x", repository="pallets/click", repository_url="u",
                base_commit=REPO["pinned_sha"], generated_at="now",
                baseline={"status": "passed", "expected_reward": 0.0}, oracle={"status": "passed", "expected_reward": 1.0})
    base.update(over)
    return ProofCertificate(**base)


def test_certificate_never_certified_with_unrun_checks():
    c = _cert()
    assert c.overall_status != "certified"


def test_certificate_seal_detects_tampering():
    d = seal(_cert().model_dump())
    assert verify_seal(d)
    d["task_name"] = "tampered"
    assert not verify_seal(d)


# ---- harbor package ------------------------------------------------------------------------
def test_test_sh_node_id_regex_keeps_ids_with_spaces():
    rx = re.compile(r"^(PASSED|FAILED|ERROR) (.+?)(?: - .*)?\s*$")
    assert rx.match("PASSED tests/a.py::t[a b-1]").group(2) == "tests/a.py::t[a b-1]"
    assert rx.match("FAILED tests/a.py::t[x y] - assert 1 == 2").group(2) == "tests/a.py::t[x y]"
    assert "(.+?)" in harbor_exporter.TEST_SH


@pytest.mark.integration
def test_package_generation_and_schema(clone, by_slug, tmp_path):
    c = by_slug["group-aliases"]
    patch = Path(c["bundle"]["patch_path"]).read_text(encoding="utf-8")
    tests = {Path(p).name: Path(p).read_text(encoding="utf-8") for p in c["bundle"]["test_paths"]}
    d = harbor_exporter.build_package(tmp_path, "PRISM-001", "group-aliases", c, REPO, patch, tests,
                                      ["tests/test_prism_group_aliases.py::t"], ["tests/test_core.py::t"],
                                      "python -m pytest tests")
    r = harbor_exporter.validate_structure(Path(d))
    assert r["ok"], r
    assert "git apply" in (Path(d) / "solution" / "solve.sh").read_text(encoding="utf-8")
