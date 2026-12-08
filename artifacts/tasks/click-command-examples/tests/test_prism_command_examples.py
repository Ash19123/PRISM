import pytest

import click
from click.testing import CliRunner
ENTRIES = [("zeta run", "Run the thing"), ("alpha", "Second entry")]
TITLE = 'Examples:'


def helptext(cmd):
    result = CliRunner().invoke(cmd, ["--help"])
    assert result.exit_code == 0, result.output
    return result.output


def test_stored_as_list_of_tuples():
    """AC-1"""
    cmd = click.Command("c", examples=[["a", "b"], ("c", "d")])
    assert cmd.examples == [("a", "b"), ("c", "d")]


def test_default_empty():
    """AC-1"""
    assert click.Command("c").examples == []


@pytest.mark.parametrize("bad", [[("only",)], [("a", "b", "c")], [("", "text")]])
def test_invalid_entries(bad):
    """AC-2"""
    with pytest.raises(ValueError):
        click.Command("c", examples=bad)


def test_empty_description_allowed():
    """AC-2"""
    assert click.Command("c", examples=[("x", "")]).examples == [("x", "")]


def test_section_lists_entries_in_order():
    """AC-3"""
    @click.command(examples=ENTRIES)
    def cli():
        pass

    out = helptext(cli)
    assert TITLE in out
    assert out.index("zeta run") < out.index("alpha")
    lines = [x.strip() for x in out.splitlines()]
    assert any(x.startswith("zeta run") and x.endswith("Run the thing") for x in lines)
    assert any(x.startswith("alpha") and x.endswith("Second entry") for x in lines)


def test_position_between_options_and_epilog():
    """AC-4"""
    @click.command(examples=ENTRIES, epilog="THE-EPILOG")
    def cli():
        pass

    out = helptext(cli)
    assert out.index("Options:") < out.index(TITLE) < out.index("THE-EPILOG")


def test_position_after_commands_for_group():
    """AC-4"""
    @click.group(examples=ENTRIES)
    def cli():
        pass

    @cli.command()
    def sub():
        pass

    out = helptext(cli)
    assert out.index("Commands:") < out.index(TITLE)


@pytest.mark.parametrize("extra", [{}, {"examples": []}])
def test_unchanged_without_entries(extra):
    """AC-5"""
    cmd = click.Command("c", help="Doc.", **extra)
    assert cmd.examples == []
    assert TITLE not in helptext(cmd)
