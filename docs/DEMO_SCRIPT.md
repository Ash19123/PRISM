# Demo script (about 6 minutes)

Pre-flight: Docker running, machine plugged in and awake. Serve the UI (`scripts/run.sh`, or uvicorn on Windows) and open
http://localhost:8000. The committed run loads automatically.

1. **Command Center.** A pinned commit in, proof-carrying tasks out. 8 candidates, 5 certified, 2 rejected, 1 unused reserve.
2. **Start a run** (`run_pipeline.py --seed 7`) in a terminal and show candidates being synthesized. It takes about 15
   minutes, so continue with the recorded results while it runs.
3. **Pipeline Observatory.** The 16 stages; open stage 7 for the novelty rejection.
4. **Feature Task Studio.** One generated task: instruction, patch, tests. Then a rejected negative control.
5. **Proof Laboratory.** The check matrix; mutation results; "seal verified".
6. **Diversity Engine.** The pairwise comparison.
7. **Harbor Export Center.** nop 0.0, oracle 1.0, the exact command.
8. **Reward rule.** `artifacts/evidence/partial_credit.json`: half a feature 0.8667, broken regression 0.0.

If asked "did you write these tasks by hand?": the operators were written with a coding agent; each task is assembled at
run time from a seed; variety is limited to 25 variants. Say so.
