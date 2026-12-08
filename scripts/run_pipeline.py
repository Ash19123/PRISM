"""Run the PRISM pipeline from the command line (blocking).

Usage: python scripts/run_pipeline.py [--seed N] [--source synth|library|both]
"""
import argparse
import os
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))

parser = argparse.ArgumentParser()
parser.add_argument("repository", nargs="?")
parser.add_argument("--seed", type=int, help="reproduce a batch exactly")
parser.add_argument("--source", choices=["synth", "library", "both"])
args = parser.parse_args()
if args.seed is not None:
    os.environ["PRISM_SEED"] = str(args.seed)
if args.source:
    os.environ["PRISM_SOURCE"] = args.source

from app.core import database as dbm  # noqa: E402
from app.services import pipeline  # noqa: E402


def main() -> int:
    dbm.init_db()
    run_id = pipeline.start_run(args.repository)
    last = 0
    while True:
        for ev in dbm.list_events(run_id, after_id=last):
            last = ev["id"]
            print(f"[{ev['level']:7}] s{ev['stage_num'] or '-'} {ev['message']}", flush=True)
        run = dbm.get_run(run_id)
        if run and run["status"] != "running":
            print(f"\nRUN {run_id}: {run['status']}  {run['summary']}")
            return 0 if run["status"] == "completed" else 1
        time.sleep(1.5)


if __name__ == "__main__":
    raise SystemExit(main())
