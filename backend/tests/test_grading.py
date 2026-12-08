"""The packaged verifier must follow the track's reward rule."""
import json
import re

import pytest

from app.services.harbor_exporter import TEST_SH

F2P = ["tests/test_prism_x.py::a", "tests/test_prism_x.py::b", "tests/test_prism_x.py::c", "tests/test_prism_x.py::d"]
P2P = ["tests/test_core.py::old", "tests/test_core.py::spaced id[a b]"]


def grade(tmp_path, passing):
    """Run the exact grading program embedded in test.sh against a fake pytest log."""
    program = re.search("<<'PY'\n(.*?)\nPY\n", TEST_SH, re.S).group(1)
    root = tmp_path.as_posix()
    program = program.replace("/logs/verifier", root).replace("/tests/", root + "/")
    (tmp_path / "pytest_output.txt").write_text(
        "".join(f"{'PASSED' if t in passing else 'FAILED'} {t}\n" for t in F2P + P2P), encoding="utf-8")
    (tmp_path / "fail_to_pass.json").write_text(json.dumps(F2P), encoding="utf-8")
    (tmp_path / "pass_to_pass.json").write_text(json.dumps(P2P), encoding="utf-8")
    exec(compile(program, "grader", "exec"), {})
    return float((tmp_path / "reward.txt").read_text())


@pytest.mark.parametrize("passing,expected", [
    (F2P + P2P, 1.0),
    (P2P, 0.0),
    (F2P[:1] + P2P, 0.25),
    (F2P[:3] + P2P, 0.75),
    (F2P + P2P[:1], 0.0),
    ([], 0.0),
])
def test_reward_rule(tmp_path, passing, expected):
    assert grade(tmp_path, set(passing)) == expected
