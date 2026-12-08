import pytest

import click
from click.testing import CliRunner
def build(**attrs):
    @click.command()
    @click.option("--tag", multiple=True, **attrs)
    def cli(tag):
        click.echo(",".join(tag))

    return cli


def run(cli, n, **kw):
    args = []
    for i in range(n):
        args += ["--tag", f"t{i}"]
    return CliRunner().invoke(cli, args, **kw)


def test_stored_and_default():
    """AC-1"""
    opt = click.Option(["--tag"], multiple=True, at_least=1, at_most=3)
    assert (opt.at_least, opt.at_most) == (1, 3)
    plain = click.Option(["--tag"], multiple=True)
    assert (plain.at_least, plain.at_most) == (None, None)
    assert click.Option(["--one"]).at_most is None


@pytest.mark.parametrize("attrs", [{"at_least": 1}, {"at_most": 1}])
def test_requires_multiple(attrs):
    """AC-2"""
    click.Option(["--tag"], multiple=True, **attrs)
    with pytest.raises(TypeError):
        click.Option(["--tag"], **attrs)


@pytest.mark.parametrize("attrs", [{"at_least": -1}, {"at_most": -1}])
def test_negative_rejected(attrs):
    """AC-3"""
    with pytest.raises(ValueError):
        click.Option(["--tag"], multiple=True, **attrs)


def test_inverted_rejected_and_zero_allowed():
    """AC-3"""
    with pytest.raises(ValueError):
        click.Option(["--tag"], multiple=True, at_least=3, at_most=2)
    assert click.Option(["--tag"], multiple=True, at_least=0, at_most=0).at_most == 0


@pytest.mark.parametrize("given", [0, 1])
def test_too_few(given):
    """AC-4"""
    result = run(build(at_least=2), given)
    assert result.exit_code == 2
    assert "at least 2" in result.output
    assert "--tag" in result.output


def test_too_many():
    """AC-5"""
    result = run(build(at_most=2), 3)
    assert result.exit_code == 2
    assert "at most 2" in result.output
    assert "--tag" in result.output


@pytest.mark.parametrize("given", [1, 2, 3])
def test_inclusive_range(given):
    """AC-6"""
    result = run(build(at_least=1, at_most=3), given)
    assert result.exit_code == 0, result.output
    assert result.output == ",".join(f"t{i}" for i in range(given)) + "\n"


def test_environment_values_are_checked():
    """AC-6"""
    cli = build(at_most=1, envvar="PRISM_TAGS")
    result = CliRunner().invoke(cli, [], env={"PRISM_TAGS": "a b"})
    assert result.exit_code == 2
    assert "at most 1" in result.output


def test_default_is_checked():
    """AC-6"""
    result = run(build(at_most=1, default=("a", "b")), 0)
    assert result.exit_code == 2
    assert "at most 1" in result.output


def test_resilient_parsing_skips_check():
    """AC-6"""
    ctx = build(at_least=2).make_context("cli", [], resilient_parsing=True)
    assert ctx.params["tag"] == ()
