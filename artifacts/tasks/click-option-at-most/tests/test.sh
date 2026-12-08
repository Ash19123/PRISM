#!/bin/bash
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
