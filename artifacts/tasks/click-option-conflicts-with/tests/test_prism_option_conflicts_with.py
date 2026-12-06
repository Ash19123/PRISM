"""Feature tests for PRISM-OPTION-CONFLICTS-WITH (conflicts_with on click.Option).

Derived from the task specification's acceptance criteria (AC-1 .. AC-7).
"""

import click
import pytest
from click.testing import CliRunner


def make_cli():
    @click.command()
    @click.option("--json", "as_json", is_flag=True, conflicts_with="as_yaml")
    @click.option("--yaml", "as_yaml", is_flag=True)
    @click.option("--name", default="x")
    def cli(as_json, as_yaml, name):
        click.echo(f"json={as_json} yaml={as_yaml} name={name}")

    return cli


def test_ac1_either_option_alone_is_accepted():
    """AC-1: using only one of two conflicting options works."""
    runner = CliRunner()
    assert runner.invoke(make_cli(), ["--json"]).output == "json=True yaml=False name=x\n"
    assert runner.invoke(make_cli(), ["--yaml"]).output == "json=False yaml=True name=x\n"
    assert runner.invoke(make_cli(), []).exit_code == 0


def test_ac2_both_options_raise_usage_error():
    """AC-2: giving both is a usage error (exit code 2) naming both options."""
    result = CliRunner().invoke(make_cli(), ["--json", "--yaml"])
    assert result.exit_code == 2
    assert "Error: Option '--json' cannot be used together with '--yaml'." in result.output
    assert "Usage:" in result.output


def test_ac3_conflict_is_symmetric_and_order_independent():
    """AC-3: argument order on the command line does not matter."""
    result = CliRunner().invoke(make_cli(), ["--yaml", "--json"])
    assert result.exit_code == 2
    assert "'--json' cannot be used together with '--yaml'" in result.output


def test_ac4_defaults_do_not_count_as_provided():
    """AC-4: an option whose value comes from its default is not 'provided'."""

    @click.command()
    @click.option("--a", default="1", conflicts_with="b")
    @click.option("--b", default="2")
    def cli(a, b):
        click.echo(f"{a}{b}")

    runner = CliRunner()
    assert runner.invoke(cli, []).output == "12\n"
    assert runner.invoke(cli, ["--a", "9"]).output == "92\n"
    assert runner.invoke(cli, ["--b", "9"]).output == "19\n"
    assert runner.invoke(cli, ["--a", "9", "--b", "8"]).exit_code == 2


def test_ac5_environment_variables_count_as_provided():
    """AC-5: a value from an environment variable is an explicit choice."""

    @click.command()
    @click.option("--a", envvar="PRISM_A", conflicts_with="b")
    @click.option("--b", envvar="PRISM_B")
    def cli(a, b):
        click.echo("ok")

    runner = CliRunner()
    assert runner.invoke(cli, [], env={"PRISM_A": "1"}).exit_code == 0
    both_env = runner.invoke(cli, [], env={"PRISM_A": "1", "PRISM_B": "2"})
    assert both_env.exit_code == 2
    mixed = runner.invoke(cli, ["--b", "2"], env={"PRISM_A": "1"})
    assert mixed.exit_code == 2


def test_ac6_multiple_conflicts_and_sequence_form():
    """AC-6: conflicts_with accepts a sequence; any matching option triggers."""

    @click.command()
    @click.option("--fast", is_flag=True, conflicts_with=["slow", "medium"])
    @click.option("--slow", is_flag=True)
    @click.option("--medium", is_flag=True)
    def cli(fast, slow, medium):
        click.echo("ok")

    runner = CliRunner()
    assert runner.invoke(cli, ["--slow", "--medium"]).exit_code == 0
    r1 = runner.invoke(cli, ["--fast", "--medium"])
    assert r1.exit_code == 2 and "'--fast' cannot be used together with '--medium'" in r1.output
    r2 = runner.invoke(cli, ["--fast", "--slow"])
    assert r2.exit_code == 2 and "'--fast' cannot be used together with '--slow'" in r2.output


def test_ac7_misconfiguration_is_a_programming_error():
    """AC-7: self-conflicts fail at construction; unknown names fail at parse time."""
    with pytest.raises(TypeError):
        click.Option(["--a"], conflicts_with="a")

    @click.command()
    @click.option("--a", conflicts_with="missing")
    def cli(a):
        pass

    result = CliRunner().invoke(cli, ["--a", "1"])
    assert isinstance(result.exception, TypeError)
    assert "missing" in str(result.exception)


def test_attribute_defaults():
    """The attribute is exposed as a tuple and defaults to empty."""
    assert click.Option(["--a"]).conflicts_with == ()
    assert click.Option(["--a"], conflicts_with="b").conflicts_with == ("b",)
    assert click.Option(["--a"], conflicts_with=["b", "c"]).conflicts_with == ("b", "c")


def test_conflicts_work_within_subcommands():
    """Conflicts are evaluated per command, including subcommands of a group."""

    @click.group()
    def cli():
        pass

    @cli.command()
    @click.option("--x", conflicts_with="y")
    @click.option("--y")
    def run(x, y):
        click.echo("ran")

    runner = CliRunner()
    assert runner.invoke(cli, ["run", "--x", "1"]).output == "ran\n"
    assert runner.invoke(cli, ["run", "--x", "1", "--y", "2"]).exit_code == 2
