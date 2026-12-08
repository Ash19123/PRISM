"""Source edits and variant bookkeeping used by the task synthesizer."""
import ast

import pytest

from app.services import source_edit as se
from app.services import synthesizer as sy

SRC = """class A:
    def __init__(self, x: int = 1, **attrs: object) -> None:
        self.x = x

    def one(self, y: int) -> int:
        return y
"""


def test_add_parameter_before_kwargs_and_without():
    out = se.add_parameter(se.add_parameter(SRC, "A.__init__", "z: int = 2"), "A.one", "w: int = 3")
    init, one = ast.parse(out).body[0].body
    assert [a.arg for a in init.args.args] == ["self", "x", "z"]
    assert init.args.kwarg.arg == "attrs"
    assert [a.arg for a in one.args.args] == ["self", "y", "w"]


def test_missing_anchor_is_an_error():
    with pytest.raises(se.AnchorError):
        se.insert_after(SRC, "A.one", "nothing like this", "pass")


def test_every_variant_builds_a_complete_candidate():
    slugs = set()
    for _name, (build, variants) in sy.OPERATORS.items():
        for variant in variants:
            cand, _edit, tests = build(variant)
            ast.parse(tests)
            slugs.add(cand["slug"])
            for ac in cand["acceptance_criteria"]:
                assert ac["id"] in tests, (cand["slug"], ac["id"])
    assert len(slugs) == sum(sy.variant_space().values())


def test_ledger_round_trip(tmp_path):
    path = tmp_path / "ledger.json"
    assert sy.load_ledger(path) == set()
    sy.record(path, {"operator": "command-order", "variant": {"name": "command_order"}})
    assert sy.load_ledger(path) == {sy.variant_key("command-order", {"name": "command_order"})}


def test_tests_do_not_demand_unstated_error_wording():
    for _name, (build, variants) in sy.OPERATORS.items():
        for variant in variants:
            _cand, _edit, tests = build(variant)
            # "boom" is raised by the test itself, so matching it asks nothing of the solution
            assert "match=" not in tests.replace('match="boom"', "")
