import pytest

import click
from click.testing import CliRunner
def run(text, **kw):
    @click.command()
    def cli():
        click.echo("answer=" + str(click.confirm("Go", **kw)))

    return CliRunner().invoke(cli, [], input=text)


def errors(result):
    return result.output.count("Error: invalid input")


def test_unlimited_by_default():
    """AC-1"""
    result = run("a\nb\nc\nd\ny\n", **{"attempts": None})
    assert result.exit_code == 0, result.output
    assert errors(result) == 4
    assert "answer=True" in result.output


@pytest.mark.parametrize("bad", [0, -2])
def test_limit_below_one(bad):
    """AC-2"""
    result = run("y\n", **{"attempts": bad})
    assert isinstance(result.exception, ValueError)
    assert "Go" not in result.output


@pytest.mark.parametrize("limit", [1, 2, 3])
def test_abort_on_nth_invalid(limit):
    """AC-3"""
    result = run("zz\n" * limit + "y\n", **{"attempts": limit})
    assert result.exit_code == 1
    assert "Aborted!" in result.output
    assert "answer=" not in result.output
    assert errors(result) == limit


@pytest.mark.parametrize("limit", [2, 3])
def test_valid_answer_within_limit(limit):
    """AC-4"""
    result = run("zz\n" * (limit - 1) + "n\n", **{"attempts": limit})
    assert result.exit_code == 0, result.output
    assert "answer=False" in result.output
    assert errors(result) == limit - 1


def test_limit_one_valid_first_answer():
    """AC-4"""
    result = run("y\n", **{"attempts": 1})
    assert result.exit_code == 0, result.output
    assert "answer=True" in result.output


def test_default_and_abort_flag():
    """AC-5"""
    assert "answer=True" in run("\n", default=True, **{"attempts": 1}).output
    refused = run("n\n", abort=True, **{"attempts": 3})
    assert refused.exit_code == 1
    assert "answer=" not in refused.output


def test_empty_answer_without_default_counts():
    """AC-5"""
    result = run("\n\ny\n", default=None, **{"attempts": 2})
    assert result.exit_code == 1
    assert errors(result) == 2
