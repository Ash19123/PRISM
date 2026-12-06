#!/usr/bin/env python
"""Verify a PRISM proof certificate: integrity seal + 'certified' consistency.

Usage: python scripts/verify_certificate.py artifacts/certificates/PRISM-001.json [...]
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))
from app.models.certificate import REQUIRED_CHECKS, verify_seal  # noqa: E402


def main(paths: list[str]) -> int:
    bad = 0
    for p in paths:
        c = json.loads(Path(p).read_text(encoding="utf-8"))
        seal_ok = verify_seal(c)
        statuses = {k: c[k]["status"] for k in REQUIRED_CHECKS}
        consistent = (c["overall_status"] == "certified") == all(s == "passed" for s in statuses.values())
        ok = seal_ok and consistent and c["overall_status"] == "certified"
        bad += not ok
        print(f"{c['task_id']:10} seal={'OK' if seal_ok else 'BROKEN'} consistent={consistent} "
              f"status={c['overall_status']} {statuses}")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:] or sorted(map(str, Path("artifacts/certificates").glob("*.json")))))
