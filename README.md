# PRISM — Proof-Carrying Coding Task Factory

**Generate · Challenge · Verify.** PRISM turns a *pinned* open-source commit into feature-development
benchmark tasks and attaches a machine-verifiable **Proof Certificate** to each one: provenance, novelty,
solvability, regression safety, test strength and behavioural diversity. A task that does not pass every
check is rejected, and a check that has not run is shown as `NOT RUN` — never as passed.

Innodata AI Hackathon 2026 · Track 1 · Team Mentalists · Repository: `pallets/click` @
`cf19179e8e2fd54c601378cec9e0d21bb12b6fb1` (Click 8.5.1, BSD-3-Clause).

## Quick start

Needs Python **3.12+** (Harbor 0.25.0), git and a running Docker daemon. Node 18+ only for the web UI.

Linux / macOS:

```bash
git clone https://github.com/Ash19123/PRISM.git && cd PRISM
bash scripts/setup.sh
.venv/bin/python scripts/run_pipeline.py --seed 7
```

Windows (PowerShell):

```powershell
python -m venv .venv
```
```powershell
.venv\Scripts\python -m pip install -r backend/requirements.txt
```
```powershell
.venv\Scripts\python scripts/run_pipeline.py --seed 7
```

A run takes about 15 minutes. It writes task packages to `artifacts/tasks/`, certificates to
`artifacts/certificates/` and execution evidence to `artifacts/evidence/`.

* `--seed N` reproduces a batch exactly.
* Without `--seed`, each run picks a new seed and skips variants already certified on this machine, so
  repeated runs produce new tasks until the variants run out.

No model, API key or credential is needed.

## How tasks are generated

PRISM's synthesizer (`backend/app/services/synthesizer.py`) holds six **operators**, parameterised feature
recipes. For each run it picks a target and public names, edits a pristine export of the pinned commit through
AST anchors, takes `git diff` as the reference patch, and writes the instruction and behaviour tests for the
same parameters.

| Operator | Feature it builds | Variants |
|---|---|---|
| type-checks | post-conversion rules on `Choice`, `DateTime` or `Path` | 9 |
| help-section | a structured section in command help | 4 |
| invoke-hooks | hooks around a command callback | 3 |
| option-count | bounds on how often an option repeats | 3 |
| confirm-attempts | a limit on invalid answers to `click.confirm` | 3 |
| command-order | subcommands listed first | 3 |

**The limit, stated plainly:** the operators were written with a coding agent. The tasks are assembled by code,
but variety is bounded by these 25 variants, and variants of one operator are near-duplicates of each other
(the diversity gate keeps one per category within a run). It does not invent new kinds of feature.

Two stored **negative controls** are added to every run (a bug fix and a feature Click already has) to show
the gates rejecting them. Earlier hand-written bundles remain in `backend/data/candidates/`
(`--source library`).

## Sample outputs (committed run, `--seed 7`)

| Task | Feature | Feature tests | Mutants killed | Harbor nop / oracle |
|---|---|---|---|---|
| PRISM-001 `click-confirm-attempts` | `click.confirm(attempts=)` | 11 | 15/15 | 0.0 / 1.0 |
| PRISM-002 `click-path-constraints` | `click.Path(constraints=)` | 11 | 14/14 | 0.0 / 1.0 |
| PRISM-003 `click-group-command-order` | `click.Group(command_order=)` | 8 | 11/11 | 0.0 / 1.0 |
| PRISM-004 `click-option-at-most` | `click.Option(at_least=, at_most=)` | 15 | 30/30 | 0.0 / 1.0 |
| PRISM-005 `click-command-examples` | `click.Command(examples=)` | 11 | 15/15 | 0.0 / 1.0 |

Every task keeps the 2,434 baseline tests passing.

**Reward rule** (each task's `tests/test.sh`): any regression failure gives 0.0; otherwise the share of feature
tests passing. If the environment itself is broken, no reward is written. Checked with real Harbor runs
(`scripts/check_partial_credit.py`, results in `artifacts/evidence/partial_credit.json`): a half-implemented
solution scored 0.8667 (13/15), and a complete one that broke two existing tests scored 0.0.

## Pipeline

16 stages: clone, commit verification, baseline tests, repository analysis, contract mining, candidate
generation, novelty, diversity, reference implementation, feature tests, proof validation, mutation testing,
Harbor package, Harbor nop, Harbor oracle, certification. Stages 9–15 run in a validation loop: a candidate
that fails is replaced from the reserve; if the reserve runs out the run reports a shortfall.

```
frontend (React/TS/Vite)  ──REST+SSE──▶  backend (FastAPI + SQLite)
 pipeline ─ git ─ AST analysis ─ synthesizer ─ gates ─ Docker proof runs
          ─ mutation engine ─ Harbor packaging ─ Harbor nop/oracle ─ certificates
```

Generated patches, tests and mutants are validated in Docker with `--network none`, memory/CPU/pids limits
and `--cap-drop ALL`.

## Web UI

```bash
bash scripts/run.sh          # Linux/macOS, after setup.sh: http://localhost:8000
```

On Windows: `cd frontend; npm install; npm run build`, then
`.venv\Scripts\python -m uvicorn app.main:app --app-dir backend --port 8000`.
A fresh clone shows the committed run immediately (snapshot import). A read-only hosted version is described
in `docs/DEPLOYMENT.md`.

## Tests and verification

```bash
cd backend && ../.venv/bin/python -m pytest -q          # unit tests
cd ..
.venv/bin/python scripts/verify_certificate.py          # certificate seals and consistency
.venv/bin/python scripts/check_partial_credit.py        # reward rule on real Harbor
.venv/bin/harbor run -p artifacts/tasks/click-option-at-most -a oracle -k 1 -o scratch/hj -y
```

`.github/workflows/linux-verify.yml` runs setup, unit tests and a full factory run on a clean Ubuntu machine.

Before committing outputs of your own run, `python scripts/sanitize_artifacts.py` removes local paths.

## AI models and tools

* **Claude Code (Claude Sonnet 5.5)** wrote this codebase, the synthesizer's operators and the stored bundles.
* **No model is called at run time** in the committed run.
* An optional provider-agnostic model hook exists (`LLM_PROVIDER`, `LLM_MODEL`, `LLM_API_KEY`, `LLM_BASE_URL`).
  It has **not been exercised against a real model** and should be considered experimental.
* Reused components: Harbor 0.25.0, Docker, git, pytest, Python `ast`, FastAPI, Pydantic, httpx, SQLite,
  React, React Router, React Flow, Recharts, Tailwind, Lucide, Vite.
* Every verdict (novelty, diversity, mutation, certification) is computed by deterministic code.

## Known limitations

See `docs/TECHNICAL_REPORT.md`. In short: one repository; generation is bounded by hand-written operators;
novelty is heuristic; no line-coverage measurement; the model hook is untested.

**Troubleshooting:** if Docker reports `NanoCPUs can not be set`, run `wsl --shutdown` and restart Docker
Desktop. Keep the machine awake during a run: sleep stops the Docker daemon.
