"""Feature tests for PRISM-GROUP-ALIASES (command aliases on click.Group).

Derived from the task specification's acceptance criteria (AC-1 .. AC-7).
"""

import click
import pytest
from click.testing import CliRunner


def make_cli():
    @click.group()
    def cli():
        pass

    @cli.command(aliases=["d", "dep"])
    @click.argument("target", default="prod")
    def deploy(target):
        """Deploy the application."""
        click.echo(f"deploying to {target}")

    @cli.command()
    def status():
        """Show the status."""
        click.echo("ok")

    return cli


def test_ac1_alias_invokes_command():
    """AC-1: invoking a subcommand through any alias runs the same command."""
    runner = CliRunner()
    for name in ("deploy", "d", "dep"):
        result = runner.invoke(make_cli(), [name, "staging"])
        assert result.exit_code == 0, result.output
        assert result.output == "deploying to staging\n"


def test_ac2_get_command_resolves_alias():
    """AC-2: Group.get_command returns the registered command for an alias."""
    cli = make_cli()
    ctx = click.Context(cli)
    assert cli.get_command(ctx, "d") is cli.get_command(ctx, "deploy")
    assert cli.get_command(ctx, "dep") is cli.commands["deploy"]
    assert cli.get_command(ctx, "nope") is None


def test_ac3_list_commands_excludes_aliases():
    """AC-3: aliases are not exported as separate commands."""
    cli = make_cli()
    ctx = click.Context(cli)
    assert cli.list_commands(ctx) == ["deploy", "status"]
    assert sorted(cli.commands) == ["deploy", "status"]


def test_ac4_help_shows_aliases_next_to_name():
    """AC-4: the Commands section annotates a command with its aliases."""
    result = CliRunner().invoke(make_cli(), ["--help"])
    assert result.exit_code == 0
    assert "deploy (d, dep)" in result.output
    assert "Deploy the application." in result.output
    lines = [ln.strip() for ln in result.output.splitlines()]
    # Aliases do not get a row of their own, and commands without aliases
    # are rendered unchanged.
    assert not any(ln.startswith("d ") or ln.startswith("dep ") for ln in lines)
    assert any(ln.startswith("status ") and "(" not in ln.split("  ")[0] for ln in lines)


def test_ac5_canonical_name_reported():
    """AC-5: the context reports the canonical command name, not the alias."""
    seen = {}

    @click.group()
    @click.pass_context
    def cli(ctx):
        pass

    @cli.command(aliases=["go"])
    @click.pass_context
    def run(ctx):
        seen["info_name"] = ctx.info_name
        seen["parent_invoked"] = ctx.parent.invoked_subcommand
        seen["command_path"] = ctx.command_path

    result = CliRunner().invoke(cli, ["go"], prog_name="tool")
    assert result.exit_code == 0, result.output
    assert seen == {
        "info_name": "run",
        "parent_invoked": "run",
        "command_path": "tool run",
    }


def test_ac6_conflicts_raise_value_error():
    """AC-6: reserved or duplicate names are rejected when registering."""

    @click.group()
    def cli():
        pass

    @click.command()
    def one():
        pass

    @click.command()
    def two():
        pass

    cli.add_command(one, aliases=["1"])
    with pytest.raises(ValueError):
        cli.add_command(two, aliases=["1"])  # alias already taken by an alias
    with pytest.raises(ValueError):
        cli.add_command(two, aliases=["one"])  # collides with a command name
    with pytest.raises(ValueError):
        cli.add_command(two, aliases=["two"])  # same as its own name
    with pytest.raises(ValueError):
        cli.add_command(two, aliases=["x", "x"])  # repeated alias
    with pytest.raises(ValueError):
        cli.add_command(two, aliases=[""])  # empty alias
    # A rejected registration leaves the group untouched.
    assert sorted(cli.commands) == ["one"]
    assert cli.aliases == {"1": "one"}

    # Adding an alias whose name was previously registered as a command later.
    two_cmd = click.Command("alpha", callback=lambda: None)
    cli.add_command(two_cmd)
    with pytest.raises(ValueError):
        cli.add_command(click.Command("beta"), aliases=["alpha"])


def test_ac7_groups_and_add_command_support_aliases():
    """AC-7: nested groups and add_command(..., aliases=...) work the same way."""

    @click.group()
    def cli():
        pass

    @cli.group(aliases=["cfg"])
    def config():
        """Configuration."""

    @config.command(aliases=["ls"])
    def list_():
        click.echo("listing")

    extra = click.Command("extra", callback=lambda: click.echo("extra!"))
    cli.add_command(extra, name="more", aliases=["m"])

    runner = CliRunner()
    assert runner.invoke(cli, ["cfg", "ls"]).output == "listing\n"
    assert runner.invoke(cli, ["config", "list-"]).output == "listing\n"
    assert runner.invoke(cli, ["m"]).output == "extra!\n"
    assert runner.invoke(cli, ["more"]).output == "extra!\n"
    assert "config (cfg)" in runner.invoke(cli, ["--help"]).output


def test_unknown_command_still_errors():
    """Aliasing does not change the error for an unknown command."""
    result = CliRunner().invoke(make_cli(), ["deplo"])
    assert result.exit_code == 2
    assert "No such command 'deplo'" in result.output


def test_hidden_command_aliases_are_not_listed():
    """A hidden command is hidden from help together with its aliases."""

    @click.group()
    def cli():
        pass

    @cli.command(hidden=True, aliases=["sec"])
    def secret():
        click.echo("psst")

    result = CliRunner().invoke(cli, ["--help"])
    assert "secret" not in result.output and "sec" not in result.output
    assert CliRunner().invoke(cli, ["sec"]).output == "psst\n"
