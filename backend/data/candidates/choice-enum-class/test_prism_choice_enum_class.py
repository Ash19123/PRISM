"""Feature tests for PRISM-CHOICE-ENUM-CLASS (Choice built from an Enum class).

Derived from the task specification's acceptance criteria (AC-1 .. AC-3).
"""

import enum

import click
import pytest
from click.testing import CliRunner


class Color(enum.Enum):
    RED = "red"
    GREEN = "green"


def test_ac1_member_name_converts_to_member():
    """AC-1: Choice(EnumClass) converts a member name into the member."""
    choice = click.Choice(Color)
    assert choice.convert("RED", None, None) is Color.RED
    assert choice.convert("GREEN", None, None) is Color.GREEN


def test_ac2_unknown_names_fail():
    """AC-2: unknown names fail with BadParameter."""
    with pytest.raises(click.BadParameter):
        click.Choice(Color).convert("BLUE", None, None)
    with pytest.raises(click.BadParameter):
        click.Choice(Color).convert("red", None, None)


def test_ac3_help_lists_member_names_and_callback_gets_member():
    """AC-3: help shows member names; the command receives the member."""

    @click.command()
    @click.option("--color", type=click.Choice(Color))
    def cli(color):
        click.echo(repr(color))

    runner = CliRunner()
    assert "--color [RED|GREEN]" in runner.invoke(cli, ["--help"]).output
    assert runner.invoke(cli, ["--color", "GREEN"]).output == "<Color.GREEN: 'green'>\n"
