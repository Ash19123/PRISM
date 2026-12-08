import pytest

import click
from click.testing import CliRunner
def build(**attrs):
    group = click.Group("g", **attrs)
    for name in ["delta", "alpha", "charlie", "bravo"]:
        group.add_command(click.Command(name))
    return group


def listed(group):
    return group.list_commands(click.Context(group))


def test_stored_as_tuple():
    """AC-1"""
    assert click.Group("g", command_order=["b", "a"]).command_order == ("b", "a")
    assert click.Group("g").command_order == ()


def test_string_rejected():
    """AC-2"""
    assert click.Group("g", command_order=["alpha"]).command_order == ("alpha",)
    with pytest.raises(TypeError):
        click.Group("g", command_order="alpha")


def test_repeated_name_rejected():
    """AC-3"""
    with pytest.raises(ValueError):
        click.Group("g", command_order=["a", "b", "a"])


def test_named_first_then_alphabetical():
    """AC-4"""
    group = build(command_order=["charlie", "alpha"])
    assert listed(group) == ["charlie", "alpha", "bravo", "delta"]


def test_unknown_ignored_then_picked_up():
    """AC-5"""
    group = build(command_order=["zulu", "delta"])
    assert listed(group) == ["delta", "alpha", "bravo", "charlie"]
    group.add_command(click.Command("zulu"))
    assert listed(group) == ["zulu", "delta", "alpha", "bravo", "charlie"]


def test_help_follows_order():
    """AC-6"""
    result = CliRunner().invoke(build(command_order=["delta"]), ["--help"])
    assert result.exit_code == 0, result.output
    body = result.output.split("Commands:")[1]
    assert [x.split()[0] for x in body.strip().splitlines()] == ["delta", "alpha", "bravo", "charlie"]


def test_shell_completion_follows_order():
    """AC-6"""
    group = build(command_order=["delta"])
    items = group.shell_complete(click.Context(group), "")
    assert [i.value for i in items] == ["delta", "alpha", "bravo", "charlie"]


def test_alphabetical_without_names():
    """AC-6"""
    group = build()
    assert group.command_order == ()
    assert listed(group) == ["alpha", "bravo", "charlie", "delta"]
