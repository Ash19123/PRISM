import pytest

import click
from click.testing import CliRunner
GOOD = 'report.txt'


def text(v):
    return str(v)


def run(type_, args):
    @click.command()
    @click.option("--value", type=type_)
    def cli(value):
        click.echo("none" if value is None else "got " + text(value))

    return CliRunner().invoke(cli, args)


def make(items):
    return click.Path(constraints=items)


def accept(v):
    return None


def test_single_callable_stored_as_tuple():
    """AC-1"""
    assert make(accept).constraints == (accept,)


def test_iterable_stored_as_tuple():
    """AC-1"""
    other = lambda v: None
    assert make(iter([accept, other])).constraints == (accept, other)


def test_default_is_empty():
    """AC-1"""
    assert click.Path().constraints == ()


@pytest.mark.parametrize("bad", [[1], [accept, "x"]])
def test_non_callable_rejected(bad):
    """AC-2"""
    assert make([accept]).constraints == (accept,)
    with pytest.raises(TypeError):
        make(bad)


def test_called_in_order_with_converted_value():
    """AC-3"""
    seen = []
    result = run(make([lambda v: seen.append(("a", text(v))), lambda v: seen.append(("b", text(v)))]),
                 ["--value", GOOD])
    assert result.exit_code == 0, result.output
    assert result.output == "got " + GOOD + "\n"
    assert seen == [("a", GOOD), ("b", GOOD)]


def test_first_message_wins():
    """AC-4"""
    later = []
    result = run(make([accept, lambda v: "not on friday", later.append]), ["--value", GOOD])
    assert result.exit_code == 2
    assert "not on friday" in result.output
    assert "--value" in result.output
    assert later == []


def test_empty_string_is_still_a_failure():
    """AC-4"""
    result = run(make(lambda v: ""), ["--value", GOOD])
    assert result.exit_code == 2


def test_not_called_without_value():
    """AC-5"""
    seen = []
    result = run(make(seen.append), [])
    assert result.exit_code == 0, result.output
    assert result.output == "none\n"
    assert seen == []


def test_direct_call_with_none():
    """AC-5"""
    seen = []
    assert make(seen.append)(None) is None
    assert seen == []


def test_not_called_when_conversion_fails():
    """AC-5"""
    seen = []
    strict = click.Path(exists=True, constraints=seen.append)
    result = run(strict, ["--value", "no-such-file.txt"])
    assert result.exit_code == 2
    assert seen == []
