"""Feature tests for PRISM-DURATION-PARAM-TYPE (click.Duration / click.DURATION).

Derived from the task specification's acceptance criteria (AC-1 .. AC-7).
"""

from datetime import timedelta

import click
import pytest
from click.testing import CliRunner


def convert(value, type_=None):
    return (type_ or click.DURATION).convert(value, None, None)


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("90", timedelta(seconds=90)),
        ("45s", timedelta(seconds=45)),
        ("5m", timedelta(minutes=5)),
        ("2h", timedelta(hours=2)),
        ("3d", timedelta(days=3)),
        ("2w", timedelta(weeks=2)),
        ("250ms", timedelta(milliseconds=250)),
        ("1h30m", timedelta(hours=1, minutes=30)),
        ("1w2d3h4m5s", timedelta(weeks=1, days=2, hours=3, minutes=4, seconds=5)),
        ("1.5h", timedelta(minutes=90)),
        ("0.5s", timedelta(milliseconds=500)),
        ("1.5", timedelta(seconds=1.5)),
        ("0", timedelta(0)),
        ("0s", timedelta(0)),
        ("1m30s250ms", timedelta(minutes=1, seconds=30, milliseconds=250)),
    ],
)
def test_ac1_accepted_formats(text, expected):
    """AC-1: numbers with w/d/h/m/s/ms units (and bare seconds) are parsed exactly."""
    assert convert(text) == expected


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("1H30M", timedelta(hours=1, minutes=30)),
        (" 10m ", timedelta(minutes=10)),
        ("1h 30m", timedelta(hours=1, minutes=30)),
        ("30 s", timedelta(seconds=30)),
        ("2D 12H", timedelta(days=2, hours=12)),
    ],
)
def test_ac2_case_and_whitespace_tolerance(text, expected):
    """AC-2: units are case-insensitive; surrounding/inner whitespace is tolerated."""
    assert convert(text) == expected


@pytest.mark.parametrize(
    "text",
    ["", "   ", "abc", "h", "m30", "-5s", "1h1h", "1h30", "1x", "1.2.3s", "5 minutes", "1h,30m", "1m 5"],
)
def test_ac3_invalid_values_are_rejected(text):
    """AC-3: malformed input fails with BadParameter ("is not a valid duration")."""
    with pytest.raises(click.BadParameter) as excinfo:
        convert(text)
    assert "is not a valid duration" in excinfo.value.message


def test_ac3_cli_reports_usage_error():
    @click.command()
    @click.option("--wait", type=click.DURATION)
    def cli(wait):
        click.echo(repr(wait))

    result = CliRunner().invoke(cli, ["--wait", "soon"])
    assert result.exit_code == 2
    assert "Invalid value for '--wait'" in result.output
    assert "'soon' is not a valid duration" in result.output


def test_ac4_min_and_max_bounds():
    """AC-4: Duration(min=, max=) enforce inclusive bounds."""
    bounded = click.Duration(min=timedelta(seconds=10), max=timedelta(hours=1))
    assert convert("10s", bounded) == timedelta(seconds=10)  # inclusive lower
    assert convert("1h", bounded) == timedelta(hours=1)  # inclusive upper
    assert convert("30m", bounded) == timedelta(minutes=30)
    with pytest.raises(click.BadParameter) as low:
        convert("9s", bounded)
    assert "minimum" in low.value.message
    with pytest.raises(click.BadParameter) as high:
        convert("61m", bounded)
    assert "maximum" in high.value.message
    only_min = click.Duration(min=timedelta(0))
    assert convert("0", only_min) == timedelta(0)


def test_ac5_timedelta_values_pass_through_and_are_bounded():
    """AC-5: timedelta inputs (e.g. defaults) are accepted unchanged."""
    td = timedelta(minutes=7)
    assert convert(td) is td or convert(td) == td
    bounded = click.Duration(max=timedelta(minutes=5))
    with pytest.raises(click.BadParameter):
        convert(td, bounded)

    @click.command()
    @click.option("--every", type=click.DURATION, default=timedelta(minutes=5))
    def cli(every):
        click.echo(str(every.total_seconds()))

    assert CliRunner().invoke(cli, []).output == "300.0\n"
    assert CliRunner().invoke(cli, ["--every", "2m"]).output == "120.0\n"


def test_ac6_timedelta_python_type_is_inferred():
    """AC-6: type=timedelta and timedelta defaults select the duration type."""
    assert click.types.convert_type(timedelta) is click.DURATION
    assert click.types.convert_type(None, timedelta(seconds=1)) is click.DURATION

    @click.command()
    @click.option("--ttl", type=timedelta)
    @click.option("--grace", default=timedelta(seconds=30))
    def cli(ttl, grace):
        click.echo(f"{ttl!r} {grace!r}")

    result = CliRunner().invoke(cli, ["--ttl", "1h", "--grace", "1m"])
    assert result.output == f"{timedelta(hours=1)!r} {timedelta(minutes=1)!r}\n"
    assert CliRunner().invoke(cli, ["--grace", "bogus"]).exit_code == 2


def test_ac7_public_api_and_introspection():
    """AC-7: exported names, type name, repr and info dict."""
    assert isinstance(click.DURATION, click.Duration)
    assert isinstance(click.DURATION, click.ParamType)
    assert click.DURATION.name == "duration"
    assert repr(click.DURATION) == "DURATION"
    info = click.Duration(min=timedelta(seconds=1), max=timedelta(minutes=2)).to_info_dict()
    assert info["param_type"] == "Duration"
    assert info["name"] == "duration"
    assert info["min"] == 1.0
    assert info["max"] == 120.0
    plain = click.DURATION.to_info_dict()
    assert plain["min"] is None and plain["max"] is None


def test_no_float_rounding_surprises():
    """Fractions are parsed decimally, not via binary floating point."""
    assert convert("0.1s") == timedelta(milliseconds=100)
    assert convert("2.25m") == timedelta(seconds=135)
    assert convert("0.001s") == timedelta(milliseconds=1)
    assert convert("1.0000015s") == timedelta(seconds=1, microseconds=2)  # half-up to microseconds


def test_works_with_multiple_and_arguments():
    @click.command()
    @click.argument("delay", type=click.DURATION)
    @click.option("--step", "-s", multiple=True, type=click.DURATION)
    def cli(delay, step):
        click.echo(f"{delay.total_seconds()} {[x.total_seconds() for x in step]}")

    result = CliRunner().invoke(cli, ["1m", "-s", "5s", "-s", "1h"])
    assert result.output == "60.0 [5.0, 3600.0]\n"
