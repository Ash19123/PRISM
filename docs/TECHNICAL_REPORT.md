# PRISM Technical Report

## 1. Problem and goals
Benchmark tasks for coding agents are only useful if they are *new*, *solvable*, *verifiable* and *different from each
other*. PRISM generates feature tasks from a pinned open-source commit and attaches an auditable proof for each claim.
Scope (hackathon Track 1): exactly five distinct feature tasks (no bug fixes) as Harbor 0.25.x packages.

## 2. Target repository and baseline
`pallets/click`, commit `cf19179e8e2fd54c601378cec9e0d21bb12b6fb1` (Click 8.5.1, BSD-3-Clause). Only repositories in
`PERMITTED_REPOSITORIES` (`backend/app/core/config.py`) can be run. Stage 2 verifies HEAD equals the 40-char pin and the
worktree is clean; the task Dockerfile re-fetches the SHA and asserts it. Baseline suite: 2434 passed, 24 skipped, 1 xfailed.

## 3. Architecture
FastAPI + SQLite backend (tables `runs`, `stages`, `events`, `docs`), REST plus SSE over persisted events; React/TS/Vite/
Tailwind/Recharts/React Flow UI with 7 pages. Services are separated by responsibility: `git_service`, `repository_analyzer`,
`behavioural_miner`, `feature_generator`, `novelty_checker`, `diversity_engine`, `implementation_generator`, `test_generator`,
`proof_engine`, `mutation_engine`, `harbor_exporter`, `execution_engine`, `pipeline`, `snapshot`, `llm`.

## 4. The 16-stage pipeline
clone → commit verification → baseline tests → repository analysis → contract mining → candidate generation → novelty →
diversity → reference implementation → feature tests → proof validation → mutation testing → Harbor package → Harbor nop →
Harbor oracle → certification. Stages 9–15 run in a validation/replacement loop: failures are replaced from the reserve; if
the reserve is exhausted the run ends `completed_with_shortfall` (this happened in earlier iterations of this project).
Task IDs (PRISM-001…) are assigned only at packaging, after a candidate survived.

## 5. Repository intelligence
Python `ast` over `src/click`, `tests`, `docs`: 17 modules, 81 classes, 152 functions, 387 methods, 65 public API symbols,
588 test functions. Output: symbols with signatures/docstrings/raises, dependency graph, test→symbol mapping, docs index,
directory tree. All facts are *observed*; any LLM interpretation is stored separately.

## 6. Behavioural contract mining
Heuristics over signatures, raises, docstrings and parameters produce 294 contracts and *extension points* (where a new
feature can attach). Candidates are grounded against these: every `affected_symbol` must resolve in the AST.

## 7. Candidate generation and variation strategy
Candidates are synthesized at run time by six operators (`synthesizer.py`): type-checks, help-section, invoke-hooks,
option-count, confirm-attempts, command-order. A seed chooses each operator's target and public names (25 variants in
total). The operator edits a pristine export of the pinned commit through AST anchors (`source_edit.py`), takes
`git diff` as the reference patch, and writes the instruction and tests for the same parameters. Variation across runs:
an unseeded run skips variants already certified on that machine. Variation within a run: one candidate per operator,
each in its own behavioural category. No model is called. A provider-agnostic model hook can add proposals but has not
been exercised. Two stored negative controls accompany every run. The seed-7 run had 8 candidates: 6 synthesized and 2
controls. A change-type gate rejects bug fixes/refactors/docs.

## 8. Novelty analysis
Three layers: (1) API-name collisions with existing public symbols; (2) concept-term co-occurrence inside one API doc unit
(rejecting) — this caught `choice-ignore-case` via `Context.token_normalize_func`; (3) docs/tests overlap (informational).
TF-IDF nearest APIs are recorded as evidence. A dynamic check follows in §10.

## 9. Diversity analysis
Structured profile per candidate (category, symbols, API surface, files, interactions, scenarios). Duplicate if same category
and symbol-Jaccard >= 0.5, symbol-Jaccard >= 0.75, same category and API-Jaccard >= 0.5, or TF-IDF cosine >= 0.6. Greedy by
priority. In the seed-7 run no two synthesized candidates were duplicates; the closest pair (`command-examples` and the
unused reserve `command-on-start`) was rated *similar* (text similarity 0.18).

## 10. Proof validation
In a container with no network: run the baseline suite; install the feature tests; run with and without the reference patch.
Requirements: every feature test fails on baseline and passes with the patch; all previously passing tests still pass
(2434 each). fail_to_pass and pass_to_pass lists are derived from these runs.

## 11. Mutation testing
AST mutants restricted to lines added by the patch. Operators: compare, boolop, negate_condition, branch_removed,
raise_removed, constant, statement_removed, return_none. At most 30 per task; threshold >= 0.8 over >= 8 mutants; timeouts
count as detected, syntactically invalid mutants are excluded. Seed-7 results: 15/15, 14/14, 11/11, 30/30, 15/15, with no
survivors. Read this with care: the operators write both the code and the tests from the same parameters, so a perfect
score shows the tests pin down the patch, not that the feature is rich.

## 12. Harbor packaging, grading and validation
Harbor 0.25.0 format (schema 1.4): `task.toml` (`[task]`, `[metadata]` with the 40-char `base_commit`,
`[verifier] environment_mode="shared"`), `instruction.md`, `environment/Dockerfile`, `tests/test.sh`,
`tests/test_prism_*.py`, `fail_to_pass.json`, `pass_to_pass.json`, `solution/solve.sh`. `test.sh` resets `tests/` to HEAD,
adds the feature tests and runs the whole suite. Reward: 0.0 if any regression test fails; otherwise the share of feature
tests passing; no reward if the environment is broken. `validate_structure` loads the package through Harbor's own
`TaskConfig`. `harbor run -a nop` (0.0) and `-a oracle` (1.0) ran for all five packages. Partial credit was checked with
real Harbor runs: lower bound unenforced = 0.8667 (13/15); full solution breaking 2 existing tests = 0.0.

## 13. Proof Certificate
Pydantic `ProofCertificate` with `provenance, novelty, baseline, oracle, regression, mutation, diversity` checks plus feature-test
details, artifacts and integrity. `overall_status` is derived: `certified` only if all seven are `passed`, `rejected` if any `failed`,
else `incomplete`. A sha256 seal over canonical JSON provides tamper evidence (`scripts/verify_certificate.py`).

## 14. Safety, AI usage and testing
Generated patches, tests and mutants are validated in Docker: `--network none`, memory/CPU/pids limits, `--cap-drop ALL`,
hard timeouts. Patch validation: declared files only, no test edits, forbidden-primitive scan, `git apply --check`. Test
validation: acceptance-criteria coverage, no solution leaks, no private imports.
AI: Claude Code (Claude Sonnet 5.5) wrote the code, the operators and the stored bundles. No model is called at run time.
All verdicts come from deterministic code. Unit tests are in `backend/tests`; the pipeline run is the integration test.

## 15. Known limitations
* One permitted repository. Generation is bounded by six hand-written operators and 25 variants; the tasks are small,
  single-file features.
* Variants of one operator are near-duplicates across runs (same behaviour, different names or target).
* Tests check names and behaviour stated in the instruction, but are written by the same operator as the reference patch.
  A manual review removed assertions on unstated error wording, and differently written solutions for the five seed-7
  tasks passed the tests (checked on Windows, outside Harbor).
* Mutation operators are syntactic; there is no equivalent-mutant detection and no coverage measurement.
* Novelty is heuristic over text/AST. A name search of upstream main (commit 08b803c, 2026-11-16) found none of the five
  seed-7 API names; this cannot rule out the behaviour existing under another name.
* The model hook is untested against a real model.
* A full run takes about 15 minutes. Test-id parsing relies on `pytest -rA` output.

## 16. Future work
Model-driven generation with a feedback loop from the gates; richer operators that compose; more repositories; repeated
Harbor trials to detect flakiness; asymmetric signatures on certificates.

## 17. Failure cases and manual fixes
| What happened | How it was caught | Resolution |
|---|---|---|
| option-count patch broke 8 existing Click tests (`len()` on a non-list default) | stage 11, candidate rejected, reserve promoted | manual fix to the operator |
| Tests required error wording the instructions never stated | manual review | assertions removed; a unit test now guards this |
| Two tests passed without the patch | local variant check before packaging | tests rewritten |
| Laptop standby stopped Docker mid-run; Harbor returned no reward | stage 14 rejected the candidates | run repeated with the machine kept awake |
| Docker Desktop lost cgroup CPU support | stage 3 aborted the run | full WSL restart |
| Earlier library task scored 73% on mutation | stage 12 rejected it | tests strengthened (library era) |

## 18. Reused components and core assumptions
Reused: Harbor 0.25.0 (task format and runner), Docker, git, pytest, Python `ast`, FastAPI, Pydantic, httpx, SQLite, React,
React Router, React Flow, Recharts, Tailwind, Lucide, Vite. The target repository is pallets/click (BSD-3-Clause).
Assumptions: the pinned commit's test suite passes in the container; Docker is available with cgroup limits; the build step
can reach GitHub and PyPI (test execution needs no network); a feature is new if its API names are absent and its tests fail
on the baseline.

