#!/usr/bin/env python
"""Show the verifier's partial-credit rule with real Harbor runs on a deliberately flawed solution.

Takes a packaged task that bounds option occurrences and runs two altered oracle solutions:
  partial     the lower bound is never enforced  -> reward = share of feature tests passing
  regression  the full solution plus a change that breaks existing behaviour -> reward 0.0

Usage: python scripts/check_partial_credit.py   (after a factory run; needs Docker and Harbor)
"""
import json
import re
import shutil
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
from app.core.config import settings  # noqa: E402
from app.services import execution_engine as ee  # noqa: E402

PARTIAL = """
sed -i -E 's/if self\\.[a-z_]+ is not None and count < self\\.[a-z_]+:/if False:/' src/click/core.py
"""
REGRESSION = """
sed -i 's/Aborted!/Stopped!/' src/click/core.py
"""


def find_task() -> Path:
    for d in sorted(settings.tasks_dir.iterdir()):
        if "require multiple=True" in (d / "solution" / "solve.sh").read_text(encoding="utf-8"):
            return d
    raise SystemExit("No option-bound task in artifacts/tasks; run: python scripts/run_pipeline.py --seed 7")


def run(task: Path, label: str, extra: str, work: Path) -> dict:
    copy = work / label / task.name
    shutil.copytree(task, copy)
    solve = copy / "solution" / "solve.sh"
    solve.write_text(solve.read_text(encoding="utf-8") + extra, encoding="utf-8", newline="\n")
    h = ee.run_harbor(copy, "oracle", work / label / "job")
    grading = next((work / label / "job").rglob("grading.json"), None)
    g = json.loads(grading.read_text(encoding="utf-8")) if grading else {}
    f, p = g.get("fail_to_pass", {}), g.get("pass_to_pass", {})
    return {"case": label, "reward": h["reward"],
            "feature_passed": f"{f.get('passed')}/{f.get('total')}",
            "regression_passed": f"{p.get('passed')}/{p.get('total')}",
            "expected": 0.0 if p.get("passed") != p.get("total") or not f else round(f["passed"] / f["total"], 4)}


def main() -> int:
    task = find_task()
    work = Path(tempfile.mkdtemp(prefix="prism-partial-"))
    rows = [run(task, "partial", PARTIAL, work), run(task, "regression", REGRESSION, work)]
    shutil.rmtree(work, ignore_errors=True)
    out = settings.artifacts_dir / "evidence" / "partial_credit.json"
    out.write_text(json.dumps({"task": task.name, "runs": rows}, indent=2) + "\n", encoding="utf-8")
    for r in rows:
        print(r)
    partial, regression = rows
    ok = (partial["reward"] is not None and 0 < partial["reward"] < 1 and partial["reward"] == partial["expected"]
          and regression["reward"] == 0.0)
    print("partial-credit rule:", "OK" if ok else "FAILED")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
