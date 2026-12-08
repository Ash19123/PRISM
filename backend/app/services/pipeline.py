"""The 16-stage PRISM pipeline orchestrator.

Every stage records real start/end times, logs, an output summary and (on failure) the
error. Nothing is simulated: if Docker or Harbor are unavailable the stage fails with
the actual error. Candidate-level outcomes (rejections, replacements) are persisted as
documents the UI renders directly.
"""
from __future__ import annotations

import json
import random
import shutil
import threading
import time
import traceback
import uuid
from pathlib import Path

from ..core import database as dbm
from ..core.config import get_repository, settings
from ..core.logging import get_logger
from . import (diversity_engine, execution_engine as ee, feature_generator, git_service as gs, harbor_exporter,
               implementation_generator, llm, mutation_engine, novelty_checker, proof_engine, repository_analyzer, synthesizer,
               behavioural_miner, test_generator)

log = get_logger("prism.pipeline")

STAGES = [
    (1, "clone", "Repository cloning"),
    (2, "commit_verification", "Commit verification"),
    (3, "baseline_tests", "Baseline test execution"),
    (4, "repository_analysis", "Repository intelligence analysis"),
    (5, "contract_mining", "Behavioural contract mining"),
    (6, "candidate_generation", "Feature candidate generation"),
    (7, "novelty_analysis", "Novelty analysis"),
    (8, "diversity_analysis", "Task diversity analysis"),
    (9, "reference_implementation", "Reference implementation generation"),
    (10, "feature_tests", "Feature test generation"),
    (11, "proof_validation", "Proof validation"),
    (12, "mutation_testing", "Mutation testing"),
    (13, "harbor_package", "Harbor package generation"),
    (14, "harbor_baseline", "Harbor baseline validation (nop)"),
    (15, "harbor_oracle", "Harbor oracle validation"),
    (16, "certification", "Final task certification"),
]

_run_lock = threading.Lock()
_active: dict[str, "PipelineRun"] = {}


class StageFailure(RuntimeError):
    pass


def active_run_id() -> str | None:
    return next(iter(_active), None)


def start_run(repo_slug: str | None) -> str:
    repo = get_repository(repo_slug)
    if not _run_lock.acquire(blocking=False):
        raise RuntimeError("A pipeline run is already in progress")
    run_id = time.strftime("run-%Y%m%d-%H%M%S-") + uuid.uuid4().hex[:4]
    runner = PipelineRun(run_id, repo)
    _active[run_id] = runner

    def target() -> None:
        try:
            runner.execute()
        finally:
            _active.pop(run_id, None)
            _run_lock.release()

    threading.Thread(target=target, name=run_id, daemon=True).start()
    return run_id


class PipelineRun:
    def __init__(self, run_id: str, repo: dict):
        self.run_id, self.repo = run_id, repo
        self.sha = repo["pinned_sha"]
        self.repo_path = settings.repos_dir / repo["name"]
        self.run_dir = settings.work_dir / run_id
        self.cur: int | None = None
        self._seg: dict[int, float] = {}
        self._dur: dict[int, float] = {}
        self._started: set[int] = set()
        self.analysis: dict = {}
        self.contracts: dict = {}
        self.cands: dict[str, dict] = {}
        self.order: list[str] = []
        self.accepted: list[str] = []
        self.baseline: dict = {}
        self.harbor_ver: str | None = None
        self.next_task_no = 1
        self.seed: int | None = None
        self.queue: list[str] = []

    # ------------------------------------------------------------- plumbing ---
    def emit(self, level: str, msg: str, data=None) -> None:
        dbm.add_event(self.run_id, level, msg, self.cur, data)
        getattr(log, "error" if level == "error" else "info")(msg, extra={"data": {"run": self.run_id, "stage": self.cur}})

    def begin(self, num: int) -> None:
        self.cur = num
        key, name = STAGES[num - 1][1], STAGES[num - 1][2]
        self._seg[num] = time.time()
        fields = {"status": "running", "error": None}
        if num not in self._started:
            fields["started_at"] = self._seg[num]
            self._started.add(num)
        dbm.upsert_stage(self.run_id, num, key, name, **fields)
        self.emit("info", f"Stage {num} started: {name}")

    def end(self, num: int, status: str, summary: dict | None = None, error: str | None = None) -> None:
        now = time.time()
        self._dur[num] = self._dur.get(num, 0.0) + (now - self._seg.get(num, now))
        dbm.upsert_stage(self.run_id, num, STAGES[num - 1][1], STAGES[num - 1][2], status=status, ended_at=now,
                         duration_s=round(self._dur[num], 2), summary=summary or {}, error=error)
        self.emit("error" if status == "failed" else "info",
                  f"Stage {num} {status} in {self._dur[num]:.1f}s" + (f": {error}" if error else ""))

    def save(self, slug: str) -> None:
        dbm.put_doc(self.run_id, "candidate", slug, self.cands[slug])

    def reject(self, slug: str, stage: int, reasons: list[str]) -> None:
        c = self.cands[slug]
        c["status"], c["rejected_at_stage"], c["rejection_reasons"] = "rejected", stage, reasons
        self.save(slug)
        self.emit("warning", f"Candidate {slug} REJECTED at stage {stage}: " + " | ".join(reasons)[:600])

    def live(self, stage: int | None = None) -> list[str]:
        return [s for s in self.order if self.cands[s]["status"] not in ("rejected",)]

    # --------------------------------------------------------------- execute --
    def execute(self) -> None:
        settings.ensure_dirs()
        dbm.init_db()
        dbm.create_run(self.run_id, self.repo["slug"], self.sha, {"repo": self.repo, "llm": llm.status()})
        for num, key, name in STAGES:
            dbm.upsert_stage(self.run_id, num, key, name, status="pending")
        self.emit("info", f"Run {self.run_id} started for {self.repo['slug']} @ {self.sha}")
        status = "completed"
        try:
            self.run_stage(1, self.s1_clone)
            self.run_stage(2, self.s2_verify)
            self.run_stage(3, self.s3_baseline)
            self.run_stage(4, self.s4_analysis)
            self.run_stage(5, self.s5_contracts)
            self.run_stage(6, self.s6_generate)
            self.run_stage(7, self.s7_novelty)
            self.run_stage(8, self.s8_diversity)
            self.validation_loop()
            self.run_stage(16, self.s16_certify)
            n_cert = sum(1 for s in self.accepted if self.cands[s].get("certificate", {}).get("overall_status") == "certified")
            if n_cert < settings.required_tasks:
                status = "completed_with_shortfall"
        except StageFailure as e:
            status = "failed"
            self.emit("error", f"Pipeline aborted: {e}")
        except Exception as e:  # unexpected bug: surface it, never swallow
            status = "failed"
            self.emit("error", f"Unexpected error: {e}", {"traceback": traceback.format_exc()[-3000:]})
        finally:
            self.finish(status)

    def finish(self, status: str) -> None:
        certified = [s for s in self.accepted if self.cands[s].get("certificate", {}).get("overall_status") == "certified"]
        rejected = [s for s in self.order if self.cands[s]["status"] == "rejected"]
        # stages never reached stay "pending" -> mark skipped so the UI never shows them as done
        for st in dbm.list_stages(self.run_id):
            if st["status"] == "pending":
                dbm.upsert_stage(self.run_id, st["num"], st["key"], st["name"], status="skipped")
        summary = {"candidates": len(self.order), "accepted": len(self.accepted), "rejected": len(rejected),
                   "certified": len(certified), "required": settings.required_tasks,
                   "task_ids": [self.cands[s].get("task_id") for s in certified]}
        dbm.update_run(self.run_id, status=status, ended_at=time.time(), summary=summary)
        shutil.rmtree(self.run_dir, ignore_errors=True)
        try:
            from . import snapshot
            snapshot.export_run(self.run_id)
        except Exception as e:  # snapshot is a convenience; never fail the run for it
            self.emit("warning", f"Could not export run snapshot: {e}")
        self.emit("info", f"Run finished: {status} - {summary}")

    def run_stage(self, num: int, fn) -> None:
        self.begin(num)
        try:
            summary = fn()
            self.end(num, "succeeded", summary)
        except StageFailure as e:
            self.end(num, "failed", error=str(e))
            raise
        except Exception as e:
            self.end(num, "failed", error=f"{type(e).__name__}: {e}")
            self.emit("error", "Traceback", {"traceback": traceback.format_exc()[-3000:]})
            raise StageFailure(f"stage {num} crashed: {e}") from e

    # ---------------------------------------------------------------- stages --
    def s1_clone(self) -> dict:
        r = gs.ensure_clone(self.repo["clone_url"], self.repo_path, self.emit)
        self.emit("info", f"Repository path: {self.repo_path}")
        return {"repository": self.repo["url"], **r}

    def s2_verify(self) -> dict:
        ver = gs.verify_baseline(self.repo_path, self.sha, self.repo["url"])
        self.emit("info", f"HEAD={ver['head']} (matches pin), worktree clean, tags={ver['tags']}, subject={ver['subject']!r}")
        dbm.put_doc(self.run_id, "baseline", "git", ver)
        return ver

    def s3_baseline(self) -> dict:
        ok, info = ee.docker_available()
        if not ok:
            raise StageFailure(f"Docker is not available: {info}. Start Docker Desktop and re-run.")
        self.harbor_ver = ee.harbor_version()
        if not (self.harbor_ver or "").startswith("0.25"):
            raise StageFailure(f"Harbor 0.25.x required, found {self.harbor_ver!r}")
        self.emit("info", f"Docker {info}; Harbor {self.harbor_ver}")
        b = ee.build_base_image(self.repo, self.emit)
        if b.returncode != 0:
            raise StageFailure("docker build failed: " + b.tail(1500))
        self.emit("info", "Base image built; running the untouched test suite in a container (network: none)")
        res = proof_engine.run_baseline(self.repo, self.run_dir)
        if "tests" not in res:
            raise StageFailure("baseline container failed: " + json.dumps(res)[:800])
        t = res["tests"]
        counts = proof_engine.summarize(t["outcomes"])
        self.emit("info", f"Baseline pytest: {t['summary']} ({t['duration_s']}s)")
        if res["integrity"]["head_matches_pin"] is not True or not res["integrity"]["worktree_clean"]:
            raise StageFailure(f"container baseline not pristine: {res['integrity']}")
        if counts["failed"] or counts["errors"] or t["returncode"] != 0:
            raise StageFailure(f"Original test suite does not pass on the baseline: {t['summary']}\n{t['tail'][-1200:]}")
        self.baseline = {"integrity": res["integrity"], "python": res["python"], "pytest": res["pytest"],
                         "summary": t["summary"], "duration_s": t["duration_s"], **counts,
                         "passing_ids": sorted(k for k, v in t["outcomes"].items() if v == "PASSED"),
                         "image": ee.image_tag(self.repo)}
        dbm.put_doc(self.run_id, "baseline", "tests", {k: v for k, v in self.baseline.items() if k != "passing_ids"})
        return {k: v for k, v in self.baseline.items() if k not in ("passing_ids", "integrity")}

    def s4_analysis(self) -> dict:
        self.analysis = repository_analyzer.analyze_repository(self.repo_path, self.repo, self.sha)
        dbm.put_doc(self.run_id, "analysis", "repo", self.analysis)
        o = self.analysis["overview"]
        self.emit("info", f"AST analysis: {o['python_modules']} modules, {o['classes']} classes, {o['functions']} functions, "
                          f"{o['methods']} methods, {o['test_functions']} test functions")
        return o

    def s5_contracts(self) -> dict:
        self.contracts = behavioural_miner.mine(self.analysis)
        dbm.put_doc(self.run_id, "contracts", "repo", self.contracts)
        self.emit("info", f"Mined {self.contracts['contract_count']} behavioural contracts and "
                          f"{len(self.contracts['extension_points'])} extension points")
        return {"contracts": self.contracts["contract_count"], "extension_points": len(self.contracts["extension_points"]),
                "kinds": self.contracts["extension_point_kinds"]}

    def s6_generate(self) -> dict:
        lib = self.collect_candidates()
        llm_props = feature_generator.propose_with_llm(self.analysis, self.contracts, log=self.emit)
        if not llm.configured():
            self.emit("info", "No LLM configured: no model is called in this run.")
        for c in [*lib, *llm_props]:
            c.setdefault("status", "candidate")
            self.cands[c["slug"]] = c
            self.order.append(c["slug"])
        for s in self.order:
            c = self.cands[s]
            c["checks"] = {}
            gate = feature_generator.change_type_gate(c)
            c["checks"]["change_type_gate"] = gate
            g = feature_generator.ground(c, self.analysis, self.repo_path, self.sha, self.contracts["extension_points"])
            c["checks"]["provenance"] = g
            if gate["status"] == "rejected":
                self.reject(s, 6, ["Not a feature task: " + r for r in gate["reasons"]])
            elif g["status"] != "passed":
                self.reject(s, 6, ["Not grounded in the baseline: missing " + ", ".join(
                    [f["path"] for f in g["files"] if not f["exists_at_baseline"]] + [x["id"] for x in g["symbols"] if not x["found"]])])
            else:
                self.save(s)
        kinds = [c["source"]["kind"] for c in lib]
        return {"proposed": len(self.order), "synthesized": kinds.count("synth"),
                "negative_controls": kinds.count("control"), "library": kinds.count("library"),
                "seed": self.seed, "llm": len(llm_props),
                "rejected_here": sum(1 for s in self.order if self.cands[s]["status"] == "rejected"),
                "llm_configured": llm.configured()}

    def collect_candidates(self) -> list[dict]:
        source = settings.candidate_source
        if source not in ("synth", "library", "both"):
            raise StageFailure(f"PRISM_SOURCE must be synth, library or both, not {source!r}")
        if source == "library":
            return feature_generator.load_library(settings.candidates_dir)
        fixed = bool(settings.seed)
        self.seed = int(settings.seed) if fixed else random.randrange(1, 10**6)
        used = set() if fixed else synthesizer.load_ledger(settings.ledger_path)
        out = settings.data_dir / "synth" / self.run_id
        self.emit("info", f"Synthesizing candidates with seed {self.seed} "
                          f"({len(used)} previously certified variant(s) skipped)")
        synthesizer.synthesize(self.repo_path, self.sha, out, self.seed, used, log=self.emit)
        cands = feature_generator.load_library(
            out, {"kind": "synth", "label": "synthesized at run time by a PRISM operator (no LLM)"})
        stored = feature_generator.load_library(settings.candidates_dir)
        if source == "both":
            return cands + stored
        controls = [c for c in stored if c["slug"] in synthesizer.NEGATIVE_CONTROLS]
        for c in controls:
            c["source"] = {**c["source"], "kind": "control",
                           "label": "stored negative control: the gates are expected to reject it"}
        return cands + controls

    def s7_novelty(self) -> dict:
        elig = [s for s in self.live()]
        res = novelty_checker.run([self.cands[s] for s in elig], self.analysis, self.repo_path)
        for s in elig:
            self.cands[s]["checks"]["novelty"] = res[s]
            if res[s]["status"] == "rejected":
                self.reject(s, 7, res[s]["reasons"])
            else:
                self.save(s)
                self.emit("info", f"{s}: novelty (static) passed; nearest API "
                                  f"{res[s]['nearest_apis'][0]['symbol'] if res[s]['nearest_apis'] else '-'}")
        return {"analysed": len(elig), "passed": sum(1 for s in elig if res[s]["status"] == "passed"),
                "rejected": sum(1 for s in elig if res[s]["status"] == "rejected")}

    def s8_diversity(self) -> dict:
        elig = self.live()
        out = diversity_engine.analyse([self.cands[s] for s in self.order], elig)
        dbm.put_doc(self.run_id, "diversity", "matrix", out)
        for s in elig:
            d = out["decisions"][s]
            self.cands[s]["checks"]["diversity"] = {**d, "evidence": [
                f"vs {p['a'] if p['b'] == s else p['b']}: {p['verdict']} (symbols {p['symbol_jaccard']:.2f}, "
                f"api {p['api_jaccard']:.2f}, text {p['text_similarity']:.2f}, same category: {p['same_category']})"
                for p in d.get("compared_with", [])]}
            if d["status"] == "rejected":
                self.reject(s, 8, d["reasons"])
            else:
                self.save(s)
        viable = [s for s in out["accepted_order"]]
        self.queue = viable
        self.emit("info", f"{len(viable)} behaviourally distinct viable candidates: {viable}")
        return {"viable": viable, "rejected": [s for s in elig if out["decisions"][s]["status"] == "rejected"],
                "categories": sorted({self.cands[s]["category"] for s in viable})}

    # ------------------------------------------------- validation + harbor loop
    def validation_loop(self) -> None:
        reserve = list(self.queue)
        need = settings.required_tasks
        round_no = 0
        while len(self.accepted) < need and reserve:
            batch, reserve = reserve[: need - len(self.accepted)], reserve[need - len(self.accepted):]
            round_no += 1
            self.emit("info", f"Validation round {round_no}: {batch} (reserve: {reserve})")
            for s in batch:
                self.cands[s]["status"] = "active"
                self.cands[s]["validation_round"] = round_no
                self.save(s)
            survivors = batch
            for num, fn in ((9, self.s9_implementation), (10, self.s10_tests), (11, self.s11_proof), (12, self.s12_mutation)):
                survivors = self.run_stage_batch(num, fn, survivors)
            survivors = self.run_stage_batch(13, self.s13_package, survivors)
            survivors = self.run_stage_batch(14, self.s14_harbor_nop, survivors)
            survivors = self.run_stage_batch(15, self.s15_harbor_oracle, survivors)
            for s in survivors:
                self.cands[s]["status"] = "accepted"
                self.accepted.append(s)
                self.save(s)
            if len(self.accepted) < need and reserve:
                self.emit("warning", f"{need - len(self.accepted)} candidate(s) failed validation; promoting replacement(s) from the reserve")

    def run_stage_batch(self, num: int, fn, slugs: list[str]) -> list[str]:
        if not slugs:
            return []
        self.begin(num)
        try:
            ok = []
            for s in slugs:
                try:
                    if fn(s):
                        ok.append(s)
                except StageFailure:
                    raise
                except Exception as e:
                    self.emit("error", f"{s}: stage {num} error {type(e).__name__}: {e}", {"traceback": traceback.format_exc()[-2000:]})
                    self.reject(s, num, [f"stage error: {type(e).__name__}: {e}"])
            self.end(num, "succeeded", {"passed": ok, "rejected": [s for s in slugs if s not in ok]})
            return ok
        except StageFailure as e:
            self.end(num, "failed", error=str(e))
            raise

    def s9_implementation(self, s: str) -> bool:
        c = self.cands[s]
        patch, origin = implementation_generator.load_reference(c)
        if patch is None:
            patch, origin = implementation_generator.generate_with_llm(c, self.emit)
        if patch is None:
            c["checks"]["implementation"] = {"status": "failed", "problems": ["no reference implementation available"], "origin": origin}
            self.reject(s, 9, ["No reference implementation: " + origin["label"]])
            return False
        ev = implementation_generator.validate_patch(c, patch, self.repo_path, self.sha, self.repo["package_dir"])
        ev["origin"] = origin
        c["patch"] = patch
        c["checks"]["implementation"] = ev
        if ev["status"] != "passed":
            self.reject(s, 9, ev["problems"])
            return False
        self.emit("info", f"{s}: reference patch ({ev['additions']}+ / {ev['deletions']}-, files {ev['files']}) validated")
        self.save(s)
        return True

    def s10_tests(self, s: str) -> bool:
        c = self.cands[s]
        files = test_generator.load_tests(c) or test_generator.generate_with_llm(c, self.emit)
        ev = test_generator.validate_tests(c, files)
        c["tests"] = files
        c["checks"]["tests"] = ev
        if ev["status"] != "passed":
            self.reject(s, 10, ev["problems"])
            return False
        self.emit("info", f"{s}: {ev['test_function_count']} spec-derived tests cover {len(ev['criteria_coverage'])} acceptance criteria")
        self.save(s)
        return True

    def s11_proof(self, s: str) -> bool:
        c = self.cands[s]
        self.emit("info", f"{s}: Docker proof run (baseline vs reference patch, network: none)")
        ev = proof_engine.run_proof(self.repo, c, c["patch"], c["tests"], self.run_dir)
        c["checks"]["proof"] = ev
        if ev["status"] != "passed":
            self.reject(s, 11, ev["problems"])
            return False
        self.emit("info", f"{s}: baseline {ev['baseline']['feature_failed']}/{ev['feature_test_count']} feature tests fail; "
                          f"oracle {ev['oracle']['feature_passed']}/{ev['feature_test_count']} pass; "
                          f"{len(ev['pass_to_pass'])} regression tests preserved")
        self.save(s)
        return True

    def s12_mutation(self, s: str) -> bool:
        c = self.cands[s]
        wt = gs.export_worktree(self.repo_path, self.sha, self.run_dir / f"wt-{s}")
        try:
            gs.apply_patch(wt, c["patch"])
            gen = mutation_engine.generate(wt, gs.patch_added_ranges(c["patch"]))
        finally:
            gs.remove_tree(wt)
        self.emit("info", f"{s}: generated {gen['generated']} mutants, running {gen['selected']} in Docker "
                          f"(operators: {', '.join(gen['operators'])})")
        ev = proof_engine.run_mutation(self.repo, c, c["patch"], c["tests"], gen["mutants"], self.run_dir)
        ev["generation"] = {k: v for k, v in gen.items() if k != "mutants"}
        c["checks"]["mutation"] = ev
        if "mutants" in ev:
            self.emit("info", f"{s}: mutation score {ev['killed']}/{ev['total']} ({ev['score']:.0%}); "
                              f"{len(ev['surviving'])} survivor(s) reported")
        if ev["status"] != "passed":
            self.reject(s, 12, ev["problems"])
            return False
        self.save(s)
        return True

    def s13_package(self, s: str) -> bool:
        c = self.cands[s]
        task_id = f"PRISM-{self.next_task_no:03d}"
        self.next_task_no += 1
        name = f"{self.repo['name']}-{s}"
        proof = c["checks"]["proof"]
        task_dir = harbor_exporter.build_package(settings.tasks_dir, task_id, name, c, self.repo, c["patch"], c["tests"],
                                                 proof["fail_to_pass"], proof["pass_to_pass"], self.repo["test_command"])
        struct = harbor_exporter.validate_structure(task_dir)
        c.update(task_id=task_id, task_name=name, task_dir=task_dir.relative_to(settings.root).as_posix())
        c["checks"]["package"] = struct
        if not struct["ok"]:
            self.reject(s, 13, [f"Harbor package structure invalid: {struct}"])
            return False
        self.emit("info", f"{s}: package {task_id} written to {c['task_dir']} ({len(struct['files'])} files, schema ok)")
        self.save(s)
        return True

    def _harbor(self, s: str, agent: str) -> dict:
        c = self.cands[s]
        task_dir = settings.root / c["task_dir"]
        out = settings.harbor_jobs_dir / s / agent
        if out.exists():
            shutil.rmtree(out, ignore_errors=True)
        self.emit("info", f"{s}: harbor run -p {c['task_dir']} -a {agent} -k 1 -o {out.relative_to(settings.root).as_posix()} --no-delete -y")
        h = ee.run_harbor(task_dir, agent, out)
        # keep compact evidence in the repo
        ev_dir = settings.artifacts_dir / "evidence" / s / agent
        ev_dir.mkdir(parents=True, exist_ok=True)
        grading = None
        trial_path = (h.get("trial") or {}).get("result_path")
        if trial_path:
            tdir = Path(trial_path).parent
            shutil.copy2(trial_path, ev_dir / "trial_result.json")
            for f in ("verifier/grading.json", "verifier/reward.txt"):
                if (tdir / f).exists():
                    shutil.copy2(tdir / f, ev_dir / Path(f).name)
            if (tdir / "verifier" / "grading.json").exists():
                grading = json.loads((tdir / "verifier" / "grading.json").read_text(encoding="utf-8"))
            if (tdir / "verifier" / "pytest_output.txt").exists():
                tail = (tdir / "verifier" / "pytest_output.txt").read_text(encoding="utf-8", errors="replace")[-6000:]
                (ev_dir / "pytest_output_tail.txt").write_text(tail, encoding="utf-8")
        (ev_dir / "harbor_command.txt").write_text(h["command"] + "\n", encoding="utf-8")
        h["grading"] = grading
        h["evidence_dir"] = ev_dir.relative_to(settings.root).as_posix()
        self.emit("info", f"{s}: harbor {agent} reward={h['reward']} (exit {h['returncode']}, {h['duration_s']}s)")
        return h

    def s14_harbor_nop(self, s: str) -> bool:
        c = self.cands[s]
        h = self._harbor(s, "nop")
        c["checks"]["harbor_baseline"] = h
        g = h.get("grading") or {}
        ok = h["reward"] == 0.0 and h["returncode"] == 0 and \
            g.get("fail_to_pass", {}).get("passed", -1) == 0 and \
            g.get("pass_to_pass", {}).get("passed") == g.get("pass_to_pass", {}).get("total")
        if not ok:
            self.reject(s, 14, [f"Harbor nop baseline expected reward 0.0 with all feature tests failing and regression tests passing; "
                                f"got reward={h['reward']} grading={g}"])
            return False
        self.save(s)
        return True

    def s15_harbor_oracle(self, s: str) -> bool:
        c = self.cands[s]
        h = self._harbor(s, "oracle")
        c["checks"]["harbor_oracle"] = h
        g = h.get("grading") or {}
        ok = h["reward"] == 1.0 and h["returncode"] == 0 and \
            g.get("fail_to_pass", {}).get("passed") == g.get("fail_to_pass", {}).get("total") and \
            g.get("pass_to_pass", {}).get("passed") == g.get("pass_to_pass", {}).get("total")
        if not ok:
            self.reject(s, 15, [f"Harbor oracle expected reward 1.0; got reward={h['reward']} grading={g}"])
            return False
        self.save(s)
        return True

    def s16_certify(self) -> dict:
        settings.certificates_dir.mkdir(parents=True, exist_ok=True)
        certified, other = [], []
        for s in self.accepted:
            c = self.cands[s]
            checks = dict(c["checks"])
            checks["patch_text"] = c["patch"]
            cert = proof_engine.build_certificate(task_id=c["task_id"], task_name=c["task_name"], repo=self.repo, cand=c,
                                                  checks=checks, task_dir=settings.root / c["task_dir"],
                                                  harbor_ver=self.harbor_ver)
            path = settings.certificates_dir / f"{c['task_id']}.json"
            path.write_text(json.dumps(cert, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
            c["certificate"] = cert
            c["certificate_path"] = path.relative_to(settings.root).as_posix()
            dbm.put_doc(self.run_id, "certificate", c["task_id"], cert)
            self.save(s)
            (certified if cert["overall_status"] == "certified" else other).append(c["task_id"])
            if cert["overall_status"] == "certified" and c.get("synthesis"):
                synthesizer.record(settings.ledger_path, c["synthesis"])
            self.emit("info", f"{c['task_id']} ({s}): overall_status={cert['overall_status']}")
        if len(certified) < settings.required_tasks:
            self.emit("warning", f"Only {len(certified)} of {settings.required_tasks} required tasks were certified")
        return {"certified": certified, "not_certified": other, "required": settings.required_tasks}
