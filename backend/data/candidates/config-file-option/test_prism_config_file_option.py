"""Feature tests for PRISM-CONFIG-FILE-OPTION (click.config_option).

Derived from the task specification's acceptance criteria (AC-1 .. AC-8).
"""

import json

import click
import pytest
from click.testing import CliRunner


def write(tmp_path, data, name="cfg.json"):
    path = tmp_path / name
    path.write_text(data if isinstance(data, str) else json.dumps(data))
    return str(path)


def make_cli(**ctx_settings):
    @click.command(context_settings=ctx_settings)
    @click.config_option()
    @click.option("--name", default="world")
    @click.option("--count", type=int, default=1)
    def cli(name, count):
        click.echo(f"{name} x{count}")

    return cli


def test_ac1_values_become_defaults(tmp_path):
    """AC-1: keys in the file (by parameter name) supply option defaults."""
    cfg = write(tmp_path, {"name": "claude", "count": 3})
    result = CliRunner().invoke(make_cli(), ["--config", cfg])
    assert result.exit_code == 0, result.output
    assert result.output == "claude x3\n"


def test_ac2_precedence_cli_then_env_then_file_then_default(tmp_path):
    """AC-2: command line > environment > config file > option default."""

    @click.command()
    @click.config_option()
    @click.option("--name", default="default", envvar="PRISM_NAME")
    def cli(name):
        click.echo(name)

    cfg = write(tmp_path, {"name": "file"})
    runner = CliRunner()
    assert runner.invoke(cli, []).output == "default\n"
    assert runner.invoke(cli, ["--config", cfg]).output == "file\n"
    assert runner.invoke(cli, ["--config", cfg], env={"PRISM_NAME": "env"}).output == "env\n"
    assert (
        runner.invoke(cli, ["--config", cfg, "--name", "cli"], env={"PRISM_NAME": "env"}).output
        == "cli\n"
    )


def test_ac2b_option_position_does_not_matter(tmp_path):
    """The file is read before other options even if --config comes last."""
    cfg = write(tmp_path, {"name": "claude"})
    result = CliRunner().invoke(make_cli(), ["--count", "9", "--config", cfg])
    assert result.output == "claude x9\n"


def test_ac3_nested_tables_configure_subcommands(tmp_path):
    """AC-3: a nested mapping provides defaults for the subcommand of that name."""

    @click.group()
    @click.config_option()
    @click.option("--verbose", is_flag=True)
    def cli(verbose):
        click.echo(f"verbose={verbose}")

    @cli.command()
    @click.option("--region", default="us")
    @click.option("--size", type=int, default=1)
    def deploy(region, size):
        click.echo(f"{region} {size}")

    @cli.command()
    @click.option("--region", default="us")
    def other(region):
        click.echo(f"other {region}")

    cfg = write(tmp_path, {"verbose": True, "deploy": {"region": "eu", "size": 4}})
    runner = CliRunner()
    result = runner.invoke(cli, ["--config", cfg, "deploy"])
    assert result.output == "verbose=True\neu 4\n"
    # Other subcommands are not affected by the deploy section.
    assert runner.invoke(cli, ["--config", cfg, "other"]).output == "verbose=True\nother us\n"
    assert runner.invoke(cli, ["--config", cfg, "deploy", "--region", "ap"]).output.endswith("ap 4\n")


def test_ac4_custom_loader_and_custom_decl(tmp_path):
    """AC-4: loader= parses any format; param_decls choose the option names."""

    def load_ini(path):
        with open(path, encoding="utf-8") as f:
            pairs = (line.split("=", 1) for line in f.read().splitlines() if line)
            return {k.strip(): v.strip() for k, v in pairs}

    @click.command()
    @click.config_option("-c", "--settings", loader=load_ini)
    @click.option("--name", default="world")
    def cli(name):
        click.echo(name)

    cfg = write(tmp_path, "name = from-ini\n", name="cfg.ini")
    runner = CliRunner()
    assert runner.invoke(cli, ["-c", cfg]).output == "from-ini\n"
    assert runner.invoke(cli, ["--settings", cfg]).output == "from-ini\n"
    assert runner.invoke(cli, ["--config", cfg]).exit_code == 2  # the default '--config' name is not defined here


def test_ac5_error_handling(tmp_path):
    """AC-5: unreadable/invalid files and non-mapping content are usage errors."""
    runner = CliRunner()
    bad_json = write(tmp_path, "{not json")
    r = runner.invoke(make_cli(), ["--config", bad_json])
    assert r.exit_code == 2
    assert "Could not load configuration from" in r.output
    assert "Invalid value for '--config'" in r.output

    not_mapping = write(tmp_path, [1, 2, 3], name="list.json")
    r = runner.invoke(make_cli(), ["--config", not_mapping])
    assert r.exit_code == 2
    assert "must be a mapping" in r.output

    r = runner.invoke(make_cli(), ["--config", str(tmp_path / "missing.json")])
    assert r.exit_code == 2
    assert "does not exist" in r.output

    def boom(path):
        raise RuntimeError("kaput")

    @click.command()
    @click.config_option(loader=boom)
    def cli():
        pass

    r = runner.invoke(cli, ["--config", write(tmp_path, {}, name="ok.json")])
    assert r.exit_code == 2 and "kaput" in r.output


def test_ac6_absent_option_changes_nothing():
    """AC-6: without --config the command behaves exactly as before."""
    seen = {}

    @click.command()
    @click.config_option()
    @click.pass_context
    def cli(ctx):
        seen["map"] = ctx.default_map

    assert CliRunner().invoke(cli, []).exit_code == 0
    assert seen["map"] is None


def test_ac7_merges_with_existing_default_map(tmp_path):
    """AC-7: file values win over context default_map; other keys survive."""

    @click.command(context_settings={"default_map": {"name": "ctx", "count": 5}})
    @click.config_option()
    @click.option("--name", default="d")
    @click.option("--count", type=int, default=0)
    def cli(name, count):
        click.echo(f"{name} {count}")

    cfg = write(tmp_path, {"name": "file"})
    runner = CliRunner()
    assert runner.invoke(cli, []).output == "ctx 5\n"
    assert runner.invoke(cli, ["--config", cfg]).output == "file 5\n"


def test_ac8_help_and_exposure():
    """AC-8: shown in help as FILE, never passed to the command callback."""
    result = CliRunner().invoke(make_cli(), ["--help"])
    assert "--config FILE" in result.output
    assert "Read default option values from this file." in result.output

    @click.command()
    @click.config_option()
    def cli(**kwargs):
        click.echo(sorted(kwargs))

    assert CliRunner().invoke(cli, []).output == "[]\n"


def test_unknown_keys_are_ignored(tmp_path):
    """Keys that match no parameter are ignored rather than rejected."""
    cfg = write(tmp_path, {"name": "n", "bogus": 1})
    assert CliRunner().invoke(make_cli(), ["--config", cfg]).output == "n x1\n"


def test_ac7b_nested_tables_merge_recursively_with_existing_default_map(tmp_path):
    """AC-7: nested mappings are merged key by key, not replaced wholesale."""

    @click.group(context_settings={"default_map": {"sub": {"a": "ctx-a", "b": "ctx-b"}}})
    @click.config_option()
    def cli():
        pass

    @cli.command()
    @click.option("--a", default="d")
    @click.option("--b", default="d")
    def sub(a, b):
        click.echo(f"{a} {b}")

    cfg = write(tmp_path, {"sub": {"b": "file-b"}})
    runner = CliRunner()
    assert runner.invoke(cli, ["sub"]).output == "ctx-a ctx-b\n"
    assert runner.invoke(cli, ["--config", cfg, "sub"]).output == "ctx-a file-b\n"


def test_ac5b_directory_is_not_accepted_as_config_file(tmp_path):
    """AC-5: the path must be an existing file; a directory is a usage error."""
    result = CliRunner().invoke(make_cli(), ["--config", str(tmp_path)])
    assert result.exit_code == 2


def test_ac2c_config_is_loaded_before_other_options_are_processed(tmp_path):
    """The file is read before any other option, so their callbacks already see its defaults."""
    seen = {}

    def probe(ctx, param, value):
        seen["tag"] = (ctx.default_map or {}).get("tag")
        return value

    @click.command()
    @click.option("--probe", callback=probe)
    @click.config_option()
    def cli(probe):
        click.echo("ok")

    cfg = write(tmp_path, {"tag": "from-file"})
    result = CliRunner().invoke(cli, ["--probe", "x", "--config", cfg])
    assert result.exit_code == 0, result.output
    assert seen["tag"] == "from-file"
