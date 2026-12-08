"""Harbor v0.25.x task package generation.

Package layout (verified against `harbor task init` and the 0.25.0 TaskConfig schema):

    <task>/
      task.toml            schema_version 1.4, [task] package info, [metadata], [verifier] ...
      instruction.md       agent-facing specification (never contains the solution or tests)
      environment/Dockerfile
      tests/test.sh, test_*.py, fail_to_pass.json, pass_to_pass.json
      solution/solve.sh    oracle: applies the reference patch

`[verifier] environment_mode = "shared"` makes Harbor run tests/test.sh inside the same
container as the agent, which is what lets the verifier grade the agent's checkout.
"""
from __future__ import annotations

import json
import shutil
from pathlib import Path

from .execution_engine import environment_dockerfile

TEST_SH = r'''#!/bin/bash
# PRISM verifier. Reward: 0.0 if any pass_to_pass (regression) test fails; otherwise
# the share of fail_to_pass (feature) tests that pass (1.0 when all do). If the
# environment itself is broken no reward is written. Results go to /logs/verifier.
set -u
mkdir -p /logs/verifier
cd /app/repo || { echo "environment error: /app/repo missing" >&2; exit 1; }

# Grade against the original test suite: discard any edits made under tests/.
git checkout -q HEAD -- tests
git clean -fdq tests
cp /tests/test_prism_*.py tests/

python -m pytest -p no:cacheprovider -p no:randomly --tb=short -q -rA tests \
    > /logs/verifier/pytest_output.txt 2>&1
echo "pytest exit code: $?" >> /logs/verifier/pytest_output.txt

python - <<'PY'
import json, re
outcomes = {}
for line in open("/logs/verifier/pytest_output.txt", encoding="utf-8", errors="replace"):
    m = re.match(r"^(PASSED|FAILED|ERROR) (.+?)(?: - .*)?\s*$", line)
    if m:
        prev = outcomes.get(m.group(2))
        if prev is None or (m.group(1) != "PASSED") > (prev != "PASSED"):
            outcomes[m.group(2)] = m.group(1)
f2p = json.load(open("/tests/fail_to_pass.json"))
p2p = json.load(open("/tests/pass_to_pass.json"))
missing_f = [t for t in f2p if outcomes.get(t) != "PASSED"]
missing_p = [t for t in p2p if outcomes.get(t) != "PASSED"]
if missing_p or not f2p:
    reward = 0.0
else:
    reward = round((len(f2p) - len(missing_f)) / len(f2p), 4)
report = {
    "reward": reward,
    "fail_to_pass": {"total": len(f2p), "passed": len(f2p) - len(missing_f), "failing": missing_f[:50]},
    "pass_to_pass": {"total": len(p2p), "passed": len(p2p) - len(missing_p), "failing": missing_p[:50]},
}
json.dump(report, open("/logs/verifier/grading.json", "w"), indent=2)
open("/logs/verifier/reward.txt", "w").write(str(reward))
print(json.dumps(report))
PY
'''


def _toml_str(s: str) -> str:
    return json.dumps(s, ensure_ascii=False)


def _toml_list(items: list[str]) -> str:
    return "[" + ", ".join(_toml_str(i) for i in items) + "]"


def render_instruction(cand: dict, repo: dict) -> str:
    ac = "\n".join(f"- {a['text']}" for a in cand["acceptance_criteria"])
    edge = "\n".join(f"- {e}" for e in cand.get("edge_cases", []))
    return f"""# {cand['title']}

You are working in a checkout of `{repo['slug']}` ({repo['url']}) in `/app/repo`. The library is installed in
editable mode with `pytest`; its test suite lives in `tests/` and is run with `python -m pytest tests`.
Implement the new feature described below in the library source under `{repo['package_dir']}/`.

## Why

{cand['user_problem']}

## What to build

{cand['capability']}

## Specification

{cand['specification'].strip()}

## Acceptance criteria

{ac}

## Edge cases to handle

{edge}

## Rules

- Implement the feature in the library source; do not edit or delete existing tests.
- Existing behaviour must keep working: the project's existing test suite must still pass unchanged.
- Keep the change focused, follow the project's style, and do not add new third-party dependencies.
- No network access or credentials are needed for this task.
"""


def render_task_toml(task_id: str, name: str, cand: dict, repo: dict, f2p: list[str], p2p_count: int,
                     test_command: str) -> str:
    desc = cand["capability"]
    keywords = ["prism", "feature", repo["name"], cand["category"]]
    return f"""schema_version = "1.4"

[task]
name = {_toml_str("prism/" + name)}
version = "1.0.0"
description = {_toml_str(desc)}
keywords = {_toml_list(keywords)}

[[task.authors]]
name = "PRISM Proof-Carrying Task Factory"

[metadata]
task_id = {_toml_str(task_id)}
title = {_toml_str(cand['title'])}
change_type = {_toml_str(cand['change_type'])}
category = {_toml_str(cand['category'])}
difficulty = {_toml_str(cand.get('difficulty', {}).get('estimated', 'medium'))}
language = {_toml_str(repo['language'])}
repository = {_toml_str(repo['url'])}
base_commit = {_toml_str(repo['pinned_sha'])}
base_ref = {_toml_str(repo['pinned_ref'])}
license = {_toml_str(repo['license'])}
test_runner = "pytest"
test_command = {_toml_str(test_command)}
fail_to_pass_count = {len(f2p)}
pass_to_pass_count = {p2p_count}
generator = "PRISM (Proof-Carrying Coding Task Factory)"

[verifier]
timeout_sec = 900.0
environment_mode = "shared"

[agent]
timeout_sec = 1800.0

[environment]
build_timeout_sec = 900.0
cpus = 2
memory_mb = 4096
os = "linux"
"""


def render_solve_sh(patch_text: str) -> str:
    marker = "PRISM_REFERENCE_PATCH"
    assert marker not in patch_text
    body = patch_text if patch_text.endswith("\n") else patch_text + "\n"
    return f"""#!/bin/bash
# Oracle solution: applies the reference patch to the pinned baseline checkout.
set -euo pipefail
cd /app/repo
git apply --whitespace=nowarn <<'{marker}'
{body}{marker}
"""


def build_package(out_root: Path, task_id: str, name: str, cand: dict, repo: dict, patch_text: str,
                  test_files: dict[str, str], f2p: list[str], p2p: list[str], test_command: str) -> Path:
    """Write the full Harbor package; returns the package directory. Existing dir is replaced."""
    task_dir = out_root / name
    if task_dir.exists():
        shutil.rmtree(task_dir)
    (task_dir / "environment").mkdir(parents=True)
    (task_dir / "tests").mkdir()
    (task_dir / "solution").mkdir()

    def w(path: Path, text: str) -> None:
        path.write_text(text, encoding="utf-8", newline="\n")

    w(task_dir / "task.toml", render_task_toml(task_id, name, cand, repo, f2p, len(p2p), test_command))
    w(task_dir / "instruction.md", render_instruction(cand, repo))
    w(task_dir / "environment" / "Dockerfile", environment_dockerfile(repo))
    w(task_dir / "tests" / "test.sh", TEST_SH)
    for fname, text in test_files.items():
        w(task_dir / "tests" / fname, text)
    w(task_dir / "tests" / "fail_to_pass.json", json.dumps(sorted(f2p), indent=2) + "\n")
    w(task_dir / "tests" / "pass_to_pass.json", json.dumps(sorted(p2p), indent=2) + "\n")
    w(task_dir / "solution" / "solve.sh", render_solve_sh(patch_text))
    return task_dir


def validate_structure(task_dir: Path) -> dict:
    """Static structural check against the required Harbor layout and the 0.25.0 schema."""
    required = ["task.toml", "instruction.md", "environment/Dockerfile", "tests/test.sh",
                "tests/fail_to_pass.json", "tests/pass_to_pass.json", "solution/solve.sh"]
    missing = [r for r in required if not (task_dir / r).exists()]
    has_tests = any(task_dir.joinpath("tests").glob("test_*.py"))
    schema_ok, schema_error = False, None
    try:
        import tomllib
        from harbor.models.task.config import TaskConfig
        cfg = TaskConfig.model_validate(tomllib.loads((task_dir / "task.toml").read_text(encoding="utf-8")))
        schema_ok = cfg.task is not None and cfg.verifier.environment_mode is not None
    except Exception as e:  # pragma: no cover - reported to the user
        schema_error = str(e)[:500]
    tree = sorted(str(p.relative_to(task_dir)).replace("\\", "/") for p in task_dir.rglob("*") if p.is_file())
    return {"missing": missing, "has_test_py": has_tests, "schema_ok": schema_ok,
            "schema_error": schema_error, "files": tree,
            "ok": not missing and has_tests and schema_ok}
