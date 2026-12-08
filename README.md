# PRISM — Proof-Carrying Coding Task Factory

**Generate · Challenge · Verify.** PRISM turns a *pinned* open-source commit into feature-development
benchmark tasks and attaches a machine-verifiable **Proof Certificate** to each one: provenance, novelty,
solvability, regression safety, test strength and behavioural diversity. A task that does not pass every
check is rejected, and a check that has not run is shown as `NOT RUN` — never as passed.

Innodata AI Hackathon 2026 · Track 1 · Repository: `pallets/click` @ `cf19179e8e2fd54c601378cec9e0d21bb12b6fb1` (Click 8.5.1, BSD-3-Clause).

## What it produces (verified, from the committed run)

| Task | Feature | Feature tests | Mutation score | Harbor nop / oracle |
|---|---|---|---|---|
| PRISM-001 `click-group-aliases` | `Group.add_command(aliases=)` | 9 | 29/29 (100%) | 0.0 / 1.0 |
| PRISM-002 `click-option-help-groups` | `Option(help_group=)` | 8 | 15/15 (100%) | 0.0 / 1.0 |
| PRISM-003 `click-option-conflicts-with` | `Option(conflicts_with=)` | 9 | 25/25 (100%) | 0.0 / 1.0 |
| PRISM-004 `click-duration-param-type` | `click.DURATION` type | 40 (parametrized) | 29/30 (97%), 1 survivor | 0.0 / 1.0 |
| PRISM-005 `click-config-file-option` | `click.config_option` | 13 | 26/30 (87%), 4 survivors | 0.0 / 1.0 |

Each task also preserves the 2,434 baseline regression tests. Survivors are reported in the certificate, not hidden.
Four further candidates were deliberately **rejected** by the gates (see `docs/USP.md`).

* Task packages: `artifacts/tasks/<name>/` (Harbor 0.25 layout)
* Certificates: `artifacts/certificates/PRISM-00N.json` (sealed with a sha256 digest)
* Execution evidence (Harbor commands, grading JSON, pytest tails): `artifacts/evidence/`
* Run snapshot (restores the UI on a fresh clone): `artifacts/run-snapshot.json`

## Architecture 

```
frontend (React/TS/Vite/Tailwind/Recharts/React Flow)  ──REST+SSE──▶  backend (FastAPI + SQLite)
                                                                         │
 16-stage pipeline ─ git ─ AST analysis ─ contract mining ─ candidate gates ─ Docker proof runs
                       ─ mutation engine ─ Harbor packaging ─ Harbor nop/oracle ─ certificates
```

The 16 stages: clone, commit verification, baseline tests, repository analysis, contract mining, candidate
generation, novelty, diversity, reference implementation, feature tests, proof validation, mutation testing,
Harbor package, Harbor nop, Harbor oracle, certification. Stages 9–15 run inside a validation/replacement loop:
a candidate that fails is replaced from the reserve until five certified tasks exist (or the reserve is empty,
in which case the run reports a shortfall rather than inventing a pass).

All generated code runs only in Docker (`--network none`, memory/CPU/pids limits, `--cap-drop ALL`), never on the host.

## Setup

Requirements: Python 3.11+, Node 18+, Docker, git.

```powershell
powershell -ExecutionPolicy Bypass -File scripts/setup.ps1
```

(or manually: `python -m venv .venv; .venv\Scripts\pip install -r backend/requirements.txt; cd frontend; npm install; npm run build`).

## Run

```powershell
.venv\Scripts\python -m uvicorn app.main:app --app-dir backend --port 8000   # API
cd frontend; npm run dev                                                      # UI on http://localhost:5173
```

Open the UI, pick the run and explore. **START GENERATION** launches a fresh run (~15 min: ~2,400 tests per
Docker run, 5 candidates × mutation testing). Headless: `.venv\Scripts\python scripts/run_pipeline.py`.
A fresh clone shows the committed run immediately (snapshot import) without rerunning anything.

## Tests and verification

```powershell
cd backend; ..\.venv\Scripts\python -m pytest -q          # 20 pipeline/API/DB tests
.venv\Scripts\python scripts/verify_certificate.py        # seal + consistency of all certificates
```

Re-validate a package with Harbor yourself:

```powershell
.venv\Scripts\harbor run -p artifacts/tasks/click-group-aliases -a nop    -k 1 -o scratch/hj/nop    -y   # reward 0.0
.venv\Scripts\harbor run -p artifacts/tasks/click-group-aliases -a oracle -k 1 -o scratch/hj/oracle -y   # reward 1.0
```

## AI models and tools

* **Claude Code (Claude Sonnet 5.5)** authored the repository-specific candidate bundles (specs, reference
  patches, feature tests) in `backend/data/candidates/` and wrote this codebase. Bundles are labelled
  `authored by coding agent (Claude Code), not runtime LLM` in the UI and certificates.
* **Runtime LLM:** optional and provider-agnostic (`LLM_PROVIDER` = `anthropic` | `openai` | `openai-compatible`,
  `LLM_MODEL`, `LLM_API_KEY`, `LLM_BASE_URL`). It can propose candidates, patches and tests, which then pass the same
  deterministic gates. **No runtime LLM was configured for the committed run**; that path is implemented but unexercised.
* Tools: Harbor 0.25.0, Docker, git, pytest, Python `ast`, FastAPI, SQLite, React, React Flow, Recharts, Tailwind, Vite.
* Every verdict (novelty, diversity, mutation, certification) is computed by deterministic code, not by an LLM.

## Known limitations

See `docs/TECHNICAL_REPORT.md` §15. Short version: only `pallets/click` is permitted; candidates come from an authored
library (LLM path untested); no line-coverage measurement; surviving mutants (5 total) are reported, mostly equivalent;
validation was run on Windows + Docker Desktop only.
