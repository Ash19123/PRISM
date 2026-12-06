"""Feature tests for PRISM-OPTION-HELP-GROUPS (help_group on click.Option).

Derived from the task specification's acceptance criteria (AC-1 .. AC-6).
"""

import click
import pytest
from click.testing import CliRunner


def sections(output):
    """Map section title -> list of option-name tokens listed under it."""
    result, current = {}, None
    for line in output.splitlines():
        if line and not line.startswith(" ") and line.endswith(":"):
            current = line[:-1]
            result[current] = []
        elif current and line.strip().startswith("-"):
            result[current].append(line.strip().split()[0].rstrip(","))
        elif current and not line.strip():
            current = None
    return result


def make_cli():
    @click.command()
    @click.option("--name", help="Who to greet.")
    @click.option("--retries", help="Retry count.", help_group="Network")
    @click.option("--timeout", help="Timeout.", help_group="Network")
    @click.option("--debug", is_flag=True, help="Debug mode.", help_group="Advanced")
    @click.option("--shout", is_flag=True, help="Shout it.")
    def cli(**kwargs):
        pass

    return cli


def test_ac1_grouped_options_get_their_own_section():
    """AC-1: options with help_group appear under a section with that title."""
    found = sections(CliRunner().invoke(make_cli(), ["--help"]).output)
    assert found["Network"] == ["--retries", "--timeout"]
    assert found["Advanced"] == ["--debug"]


def test_ac2_ungrouped_options_stay_in_options_with_help():
    """AC-2: ungrouped options (and --help) stay in the default section."""
    found = sections(CliRunner().invoke(make_cli(), ["--help"]).output)
    assert found["Options"] == ["--name", "--shout", "--help"]


def test_ac3_section_order_follows_declaration_order():
    """AC-3: Options first, then groups in order of their first option."""
    out = CliRunner().invoke(make_cli(), ["--help"]).output
    assert list(sections(out)) == ["Options", "Network", "Advanced"]

    @click.command()
    @click.option("--z", help_group="Zulu")
    @click.option("--a", help_group="Alpha")
    @click.option("--z2", help_group="Zulu")
    def cli(**kwargs):
        pass

    # Declaration order, not alphabetical order, decides the section order.
    out = CliRunner().invoke(cli, ["--help"]).output
    assert list(sections(out)) == ["Options", "Zulu", "Alpha"]
    assert sections(out)["Zulu"] == ["--z", "--z2"]


def test_ac4_hidden_options_are_omitted_and_empty_sections_dropped():
    """AC-4: hidden options never render; a section with only hidden ones is dropped."""

    @click.command()
    @click.option("--visible", help_group="Shown")
    @click.option("--secret", hidden=True, help_group="Secret")
    @click.option("--also-secret", hidden=True, help_group="Shown")
    def cli(**kwargs):
        pass

    out = CliRunner().invoke(cli, ["--help"]).output
    assert "Secret:" not in out and "--secret" not in out
    assert "--also-secret" not in out
    assert sections(out)["Shown"] == ["--visible"]


def test_ac5_only_help_group_options_no_empty_options_section():
    """AC-5: if every option is grouped, grouped sections render, help stays under Options."""

    @click.command(add_help_option=False)
    @click.option("--a", help_group="Alpha")
    def cli(a):
        pass

    out = cli.get_help(click.Context(cli))
    assert sections(out) == {"Alpha": ["--a"]}
    assert "Options:" not in out


def test_ac6_help_group_validation_and_attribute():
    """AC-6: help_group is exposed as an attribute; blank titles are rejected."""
    opt = click.Option(["--x"], help_group="Extra")
    assert opt.help_group == "Extra"
    assert click.Option(["--y"]).help_group is None
    for bad in ("", "   "):
        with pytest.raises(ValueError):
            click.Option(["--z"], help_group=bad)


def test_grouping_does_not_change_parsing():
    """Grouping affects only help rendering, never parsing or defaults."""

    @click.command()
    @click.option("--n", type=int, default=3, help_group="Numbers", show_default=True)
    def cli(n):
        click.echo(n)

    runner = CliRunner()
    assert runner.invoke(cli, []).output == "3\n"
    assert runner.invoke(cli, ["--n", "7"]).output == "7\n"
    assert "[default: 3]" in runner.invoke(cli, ["--help"]).output


def test_group_titles_are_case_sensitive_distinct_sections():
    """Titles that differ only by case are different sections."""

    @click.command()
    @click.option("--a", help_group="net")
    @click.option("--b", help_group="Net")
    def cli(a, b):
        pass

    found = sections(CliRunner().invoke(cli, ["--help"]).output)
    assert "net" in found and "Net" in found
