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

## 7. Candidate generation
Candidates come from an authored library (`backend/data/candidates/<slug>/`: `candidate.json`, `reference.patch`,
`test_prism_*.py`), written by Claude Code and labelled as such, or from the optional runtime LLM. Nine candidates were
proposed. A change-type gate rejects bug fixes/refactors/docs.

## 8. Novelty analysis
Three layers: (1) API-name collisions with existing public symbols; (2) concept-term co-occurrence inside one API doc unit
(rejecting) — this caught `choice-ignore-case` via `Context.token_normalize_func`; (3) docs/tests overlap (informational).
TF-IDF nearest APIs are recorded as evidence. A dynamic check follows in §10.

## 9. Diversity analysis
Structured profile per candidate (category, symbols, API surface, files, interactions, scenarios). Duplicate if same category
and symbol-Jaccard ≥ 0.5, symbol-Jaccard ≥ 0.75, same category and API-Jaccard ≥ 0.5, or TF-IDF cosine ≥ 0.6. Greedy by priority.
Rejected: `option-mutually-exclusive` (75% shared symbols with `option-conflicts-with`).

## 10. Proof validation
In a container with no network: run the baseline suite; install the feature tests; run with and without the reference patch.
Requirements: every feature test fails on baseline and passes with the patch; all previously passing tests still pass
(2434 each). fail_to_pass and pass_to_pass lists are derived from these runs. `choice-enum-class` was rejected here: its tests
passed on the baseline.

## 11. Mutation testing
AST mutants restricted to lines added by the patch. Operators: compare, boolop, negate_condition, branch_removed,
raise_removed, constant, statement_removed, return_none. At most 30 per task; threshold ≥ 0.8 over ≥ 8 mutants; timeouts count
as detected, syntactically invalid mutants are excluded. Results: 29/29, 15/15, 25/25, 29/30, 26/30.
`config-file-option` first scored 22/30 (73%) and was rejected; tests were then strengthened and it scored 26/30.
Survivors: Duration line 972 (a branch whose removal is not observable through the specified behaviour); config_option lines 678 and 705
(callback return value ignored since `expose_value=False`), 710 (`dir_okay` flip still yields exit code 2 via the loader error)
and 711 (`metavar="FILE"` equals Click's default for file paths). These are reported in the certificates; none was suppressed.

## 12. Harbor packaging and validation
Harbor 0.25.0 format (schema 1.4): `task.toml` (`[task]`, `[metadata]`, `[verifier] environment_mode="shared"`),
`instruction.md`, `environment/Dockerfile`, `tests/test.sh`, `tests/test_prism_*.py`, `fail_to_pass.json`, `pass_to_pass.json`,
`solution/solve.sh` (applies the reference patch). `test.sh` resets `tests/` to HEAD, adds the feature tests, runs the whole suite
and grades *all* listed ids; reward 1 only if all pass. `validate_structure` loads the package through Harbor's own `TaskConfig`.
Then `harbor run -a nop` (expected 0.0) and `-a oracle` (expected 1.0) run for real; all five packages produced 0.0 and 1.0.

## 13. Proof Certificate
Pydantic `ProofCertificate` with `provenance, novelty, baseline, oracle, regression, mutation, diversity` checks plus feature-test
details, artifacts and integrity. `overall_status` is derived: `certified` only if all seven are `passed`, `rejected` if any `failed`,
else `incomplete`. A sha256 seal over canonical JSON provides tamper evidence (`scripts/verify_certificate.py`).

## 14. Safety, AI usage and testing
Generated patches/tests/mutants execute only in Docker: `--network none`, memory/CPU/pids limits, `--cap-drop ALL`, hard timeouts.
Patch validation: declared files only, no test edits, forbidden-primitive scan, `git apply --check`. Test validation: acceptance-
criteria coverage, no solution leaks, no private imports.
AI: Claude Code (Claude Sonnet 5.5) authored the candidate library and the code; the optional runtime LLM is provider-agnostic and was
**not exercised**. All verdicts come from deterministic code. Automated tests: 20 pytest tests (git/baseline integrity, patch application,
candidate library, novelty/diversity logic, test validation, mutation, certificate seal, Harbor package generation, DB, API) in
`backend/tests`; tests needing the pinned clone are marked `integration`. The pipeline run itself is the Docker-level integration test.

## 15. Known limitations
* One permitted repository; candidates come from an authored library, so "generation" is curation + verification. The runtime-LLM
  path is implemented but unexercised.
* Mutation operators are syntactic; some survivors are equivalent mutants and no automatic equivalence detection exists.
* No line/branch coverage measurement. Tests are validated by behaviour (f2p/p2p) and mutation only.
* Novelty is heuristic over text/AST; it cannot prove a feature is absent from every downstream fork.
* Developed and validated on Windows 11 + Docker Desktop; other hosts untested. A full run takes ~15 minutes.
* Test-id parsing relies on `pytest -rA` output; ids containing ` - ` may be truncated.

## 16. Future work
Run the LLM generation path with a live key and measure acceptance; add coverage-guided mutant selection and equivalent-mutant
heuristics; more repositories; multi-run flakiness checks (repeat Harbor trials); signed certificates (asymmetric keys).
