"""Operator-based task synthesis: no language model, key or network needed.

Each *operator* is a parameterised feature recipe. At run time it picks a target and public
names from a seeded random generator, checks them against the repository analysis, edits a
pristine export of the pinned commit through AST anchors, takes `git diff` as the reference
patch, and writes the specification and behaviour tests for the same parameters.

What this is and is not: the operators themselves were written with a coding agent (Claude
Code). The tasks are assembled by code, but the variety is bounded by the operators and
their variants (see `variant_space`). Nothing here is trusted: every synthesized candidate
goes through the same gates, Docker proof, mutation testing and Harbor runs as any other.
"""
from __future__ import annotations

import json
import random
import textwrap
from pathlib import Path

from . import source_edit as se
from .git_service import export_worktree, git, remove_tree

TYPES = "src/click/types.py"
CORE = "src/click/core.py"
TERMUI = "src/click/termui.py"

HEADER = "import pytest\n\nimport click\nfrom click.testing import CliRunner\n"


def _code(text: str) -> str:
    return textwrap.dedent(text).strip("\n") + "\n"


def _candidate(*, slug, title, category, user_problem, capability, specification, criteria, edge_cases,
               files, symbols, api, terms, surface, interactions, scenarios, existing) -> dict:
    return {
        "slug": slug, "title": title, "change_type": "feature", "category": category,
        "user_problem": user_problem, "capability": capability, "specification": _code(specification),
        "expected_behaviour": [c for c in criteria[:3]],
        "acceptance_criteria": [{"id": f"AC-{i}", "text": t} for i, t in enumerate(criteria, 1)],
        "edge_cases": edge_cases, "affected_files": files, "affected_symbols": symbols, "proposed_api": api,
        "concept_terms": terms, "keywords": terms, "api_surface": surface, "interactions": interactions,
        "test_scenarios": scenarios, "existing_behaviour": existing, "difficulty": {"estimated": "medium"},
    }


# ------------------------------------------------------------------ operator 1
TYPE_TARGETS = {
    # class: (constructor, accepted command-line text, expression turning the converted value into text)
    "Choice": ("click.Choice(['alpha', 'beta', 'gamma'], {kw})", "beta", "str(v)"),
    "DateTime": ("click.DateTime({kw})", "2024-03-05", "v.strftime('%Y-%m-%d')"),
    "Path": ("click.Path({kw})", "report.txt", "str(v)"),
}


def op_type_checks(v: dict):
    cls, kw = v["target"], v["name"]
    make, good, to_text = TYPE_TARGETS[cls]
    cand = _candidate(
        slug=f"{cls.lower()}-{kw.replace('_', '-')}",
        title=f"Post-conversion {kw} on click.{cls}",
        category="type-conversion",
        user_problem=f"Rules that depend on the converted value of a `click.{cls}` currently need a callback "
                     "repeated on every option that uses the type.",
        capability=f"Let `click.{cls}` carry its own list of {kw} that run on the converted value.",
        specification=f"""
        `click.{cls}` gains a keyword argument `{kw}` (default: none).

        - `{kw}` is one callable or an iterable of callables. The instance stores them as a tuple in `.{kw}`.
        - Anything that is not callable raises `TypeError` when the type is constructed.
        - After the normal conversion succeeds, each callable is called in order with the converted value.
        - A callable returns `None` to accept the value, or a string describing the problem. The first string
          returned makes conversion fail with that exact message, reported as a normal Click usage error for
          the parameter, and later callables are not called.
        - Callables are not called when conversion itself fails, or when there is no value (`None`).
        - The converted value is passed on unchanged when every callable accepts it.
        """,
        criteria=[
            f"A single callable or an iterable is accepted and stored as a tuple in `.{kw}`.",
            "A non-callable entry raises TypeError at construction.",
            "Callables receive the converted value in order and accepted values are unchanged.",
            "The first returned string fails conversion with that message and stops later callables.",
            "Callables are not called for a missing value or a failed conversion.",
        ],
        edge_cases=["no value supplied", "several callables", "default behaviour without the argument"],
        files=[TYPES], symbols=[f"click.types.{cls}", f"click.types.{cls}.__init__"],
        api=[{"kind": "parameter", "owner": f"click.types.{cls}.__init__", "name": kw}],
        terms=[kw.split("_")[-1], "converted", "message"],
        surface=[f"{cls}({kw}=)", f"{cls}.{kw}"], interactions=["ParamType.fail", "usage errors"],
        scenarios=["acceptance", "rejection message", "ordering", "constructor validation", "missing value"],
        existing=f"click.{cls} has no hook to validate its own converted value.")

    def edit(read, write):
        src = read(TYPES)
        src = se.add_parameter(src, f"{cls}.__init__",
                               f"{kw}: t.Any = ()")
        first = "self.choices =" if cls == "Choice" else ("self.formats =" if cls == "DateTime" else "self.exists =")
        src = se.insert_before(src, f"{cls}.__init__", first, f"""
            if callable({kw}):
                {kw} = ({kw},)

            self.{kw} = tuple({kw})

            for check in self.{kw}:
                if not callable(check):
                    raise TypeError(f"{kw} must be callable, got {{check!r}}.")
            """)
        src = se.add_method(src, cls, """
            def __call__(
                self,
                value: t.Any,
                param: Parameter | None = None,
                ctx: Context | None = None,
            ) -> t.Any:
                result: t.Any = super().__call__(value, param, ctx)

                if result is None:
                    return None
            """ + f"""
                for check in self.{kw}:
                    message = check(result)

                    if message is not None:
                        self.fail(message, param, ctx)

                return result
            """)
        write(TYPES, src)

    ctor = lambda arg: make.format(kw=arg).replace(", )", ")")  # noqa: E731
    tests = HEADER + _code(f"""

    GOOD = {good!r}


    def text(v):
        return {to_text}


    def run(type_, args):
        @click.command()
        @click.option("--value", type=type_)
        def cli(value):
            click.echo("none" if value is None else "got " + text(value))

        return CliRunner().invoke(cli, args)


    def make(items):
        return {ctor(kw + "=items")}


    def accept(v):
        return None


    def test_single_callable_stored_as_tuple():
        \"\"\"AC-1\"\"\"
        assert make(accept).{kw} == (accept,)


    def test_iterable_stored_as_tuple():
        \"\"\"AC-1\"\"\"
        other = lambda v: None
        assert make(iter([accept, other])).{kw} == (accept, other)


    def test_default_is_empty():
        \"\"\"AC-1\"\"\"
        assert {ctor("")}.{kw} == ()


    @pytest.mark.parametrize("bad", [[1], [accept, "x"]])
    def test_non_callable_rejected(bad):
        \"\"\"AC-2\"\"\"
        assert make([accept]).{kw} == (accept,)
        with pytest.raises(TypeError):
            make(bad)


    def test_called_in_order_with_converted_value():
        \"\"\"AC-3\"\"\"
        seen = []
        result = run(make([lambda v: seen.append(("a", text(v))), lambda v: seen.append(("b", text(v)))]),
                     ["--value", GOOD])
        assert result.exit_code == 0, result.output
        assert result.output == "got " + GOOD + "\\n"
        assert seen == [("a", GOOD), ("b", GOOD)]


    def test_first_message_wins():
        \"\"\"AC-4\"\"\"
        later = []
        result = run(make([accept, lambda v: "not on friday", later.append]), ["--value", GOOD])
        assert result.exit_code == 2
        assert "not on friday" in result.output
        assert "--value" in result.output
        assert later == []


    def test_empty_string_is_still_a_failure():
        \"\"\"AC-4\"\"\"
        result = run(make(lambda v: ""), ["--value", GOOD])
        assert result.exit_code == 2


    def test_not_called_without_value():
        \"\"\"AC-5\"\"\"
        seen = []
        result = run(make(seen.append), [])
        assert result.exit_code == 0, result.output
        assert result.output == "none\\n"
        assert seen == []


    def test_direct_call_with_none():
        \"\"\"AC-5\"\"\"
        seen = []
        assert make(seen.append)(None) is None
        assert seen == []
    """)
    if cls == "Path":
        tests += _code(f"""

        def test_not_called_when_conversion_fails():
            \"\"\"AC-5\"\"\"
            seen = []
            strict = click.Path(exists=True, {kw}=seen.append)
            result = run(strict, ["--value", "no-such-file.txt"])
            assert result.exit_code == 2
            assert seen == []
        """).join(["\n\n", ""])
    else:
        tests += _code("""

        def test_not_called_when_conversion_fails():
            \"\"\"AC-5\"\"\"
            seen = []
            result = run(make(seen.append), ["--value", "definitely-not-valid"])
            assert result.exit_code == 2
            assert seen == []
        """).join(["\n\n", ""])
    return cand, edit, tests


# ------------------------------------------------------------------ operator 2
HELP_SECTIONS = {"examples": "Examples", "see_also": "See also", "related_commands": "Related commands",
                 "notes_list": "Notes"}


def op_help_section(v: dict):
    kw, title = v["name"], HELP_SECTIONS[v["name"]]
    cand = _candidate(
        slug=f"command-{kw.replace('_', '-')}",
        title=f"Structured '{title}' section in command help",
        category="help-rendering",
        user_problem=f"To show a block titled '{title}' in `--help` today it has to be squeezed into the epilog, "
                     "where Click rewraps it and aligns nothing.",
        capability=f"Let a command declare `{kw}` entries that render as their own aligned help section.",
        specification=f"""
        `click.Command` (and therefore `Group` and the `@click.command` decorator) gains `{kw}`, default none.

        - It is a sequence of `(term, description)` pairs, stored as a list of tuples in `.{kw}`.
        - An entry that does not have exactly two items, or whose term is an empty string, raises `ValueError`
          when the command is constructed.
        - When there is at least one entry, `--help` shows a section titled `{title}` listing the pairs as a
          two-column definition list in the given order.
        - The section appears after `Options` (and after `Commands` for a group) and before the epilog.
        - Without entries the help output is exactly what it was before.
        """,
        criteria=[
            f"Entries are stored as a list of tuples in `.{kw}` and default to an empty list.",
            "Entries of the wrong length or with an empty term raise ValueError.",
            f"Help shows a section titled `{title}` with each term and description in order.",
            "The section is placed after Options/Commands and before the epilog.",
            "Help output is unchanged when there are no entries.",
        ],
        edge_cases=["group with subcommands", "no entries", "empty sequence"],
        files=[CORE], symbols=["click.core.Command", "click.core.Command.__init__", "click.core.Command.format_help"],
        api=[{"kind": "parameter", "owner": "click.core.Command.__init__", "name": kw}],
        terms=[kw.split("_")[0], "section", "entries"],
        surface=[f"Command({kw}=)", f"Command.{kw}"], interactions=["HelpFormatter.write_dl", "epilog"],
        scenarios=["rendering", "ordering", "validation", "unchanged help"],
        existing="Command help has Usage, description, arguments, Options, Commands and epilog only.")

    def edit(read, write):
        src = read(CORE)
        src = se.add_parameter(src, "Command.__init__", f"{kw}: cabc.Sequence[tuple[str, str]] = ()")
        src = se.insert_after(src, "Command.__init__", "self.deprecated = deprecated", f"""
            self.{kw}: list[tuple[str, str]] = []

            for entry in {kw}:
                pair = tuple(entry)

                if len(pair) != 2 or pair[0] == "":
                    raise ValueError(f"{kw} entries must be (term, description), got {{entry!r}}.")

                self.{kw}.append((pair[0], pair[1]))
            """)
        src = se.insert_before(src, "Command.format_help", "self.format_epilog(", f"self.format_{kw}(ctx, formatter)")
        src = se.add_method(src, "Command", f"""
            def format_{kw}(self, ctx: Context, formatter: HelpFormatter) -> None:
                \"\"\"Writes the {title} section if there are entries.\"\"\"
                if self.{kw}:
                    with formatter.section(_({title!r})):
                        formatter.write_dl(self.{kw})
            """)
        write(CORE, src)

    tests = HEADER + _code(f"""

    ENTRIES = [("zeta run", "Run the thing"), ("alpha", "Second entry")]
    TITLE = {title + ":"!r}


    def helptext(cmd):
        result = CliRunner().invoke(cmd, ["--help"])
        assert result.exit_code == 0, result.output
        return result.output


    def test_stored_as_list_of_tuples():
        \"\"\"AC-1\"\"\"
        cmd = click.Command("c", {kw}=[["a", "b"], ("c", "d")])
        assert cmd.{kw} == [("a", "b"), ("c", "d")]


    def test_default_empty():
        \"\"\"AC-1\"\"\"
        assert click.Command("c").{kw} == []


    @pytest.mark.parametrize("bad", [[("only",)], [("a", "b", "c")], [("", "text")]])
    def test_invalid_entries(bad):
        \"\"\"AC-2\"\"\"
        with pytest.raises(ValueError):
            click.Command("c", {kw}=bad)


    def test_empty_description_allowed():
        \"\"\"AC-2\"\"\"
        assert click.Command("c", {kw}=[("x", "")]).{kw} == [("x", "")]


    def test_section_lists_entries_in_order():
        \"\"\"AC-3\"\"\"
        @click.command({kw}=ENTRIES)
        def cli():
            pass

        out = helptext(cli)
        assert TITLE in out
        assert out.index("zeta run") < out.index("alpha")
        lines = [x.strip() for x in out.splitlines()]
        assert any(x.startswith("zeta run") and x.endswith("Run the thing") for x in lines)
        assert any(x.startswith("alpha") and x.endswith("Second entry") for x in lines)


    def test_position_between_options_and_epilog():
        \"\"\"AC-4\"\"\"
        @click.command({kw}=ENTRIES, epilog="THE-EPILOG")
        def cli():
            pass

        out = helptext(cli)
        assert out.index("Options:") < out.index(TITLE) < out.index("THE-EPILOG")


    def test_position_after_commands_for_group():
        \"\"\"AC-4\"\"\"
        @click.group({kw}=ENTRIES)
        def cli():
            pass

        @cli.command()
        def sub():
            pass

        out = helptext(cli)
        assert out.index("Commands:") < out.index(TITLE)


    @pytest.mark.parametrize("extra", [{{}}, {{"{kw}": []}}])
    def test_unchanged_without_entries(extra):
        \"\"\"AC-5\"\"\"
        cmd = click.Command("c", help="Doc.", **extra)
        assert cmd.{kw} == []
        assert TITLE not in helptext(cmd)
    """)
    return cand, edit, tests


# ------------------------------------------------------------------ operator 3
HOOK_NAMES = [("before_invoke", "after_invoke"), ("pre_hooks", "post_hooks"), ("on_start", "on_finish")]


def op_invoke_hooks(v: dict):
    pre, post = v["names"]
    cand = _candidate(
        slug=f"command-{pre.replace('_', '-')}",
        title=f"Invocation hooks: {pre} and {post}",
        category="command-lifecycle",
        user_problem="Timing, auditing or result wrapping around a command callback requires custom decorators "
                     "on every command or a Command subclass.",
        capability=f"Let a command declare `{pre}` and `{post}` hooks that run around its callback.",
        specification=f"""
        `click.Command` gains two keyword arguments, `{pre}` and `{post}`, each a sequence of callables,
        stored as tuples in attributes of the same names (default empty).

        - A non-callable entry in either raises `TypeError` when the command is constructed.
        - On invocation every `{pre}` callable is called as `hook(ctx)`, in order, before the callback.
        - After the callback returns, every `{post}` callable is called as `hook(ctx, result)`, in order.
          Returning `None` keeps the result; returning anything else replaces it, and the next hook sees the
          replacement. The final result is what the command returns.
        - If the callback or a `{pre}` hook raises, the exception propagates and no `{post}` hook runs.
        - Hooks run even when the command has no callback (the result starts as `None`).
        """,
        criteria=[
            f"Hooks are stored as tuples in `.{pre}` and `.{post}` and default to empty.",
            "A non-callable hook raises TypeError at construction.",
            "Before-hooks run in order with the context, before the callback.",
            "After-hooks run in order and a non-None return replaces the result.",
            "After-hooks do not run when the callback or a before-hook raises.",
            "Hooks run for a command without a callback.",
        ],
        edge_cases=["falsy replacement values such as 0", "command without callback", "failing callback"],
        files=[CORE], symbols=["click.core.Command", "click.core.Command.__init__", "click.core.Command.invoke"],
        api=[{"kind": "parameter", "owner": "click.core.Command.__init__", "name": pre},
             {"kind": "parameter", "owner": "click.core.Command.__init__", "name": post}],
        terms=[pre.split("_")[0], "hooks", "invoke"],
        surface=[f"Command({pre}=)", f"Command({post}=)"], interactions=["Context", "Command.invoke", "return value"],
        scenarios=["ordering", "result replacement", "exceptions", "validation"],
        existing="Command.invoke calls only the callback; Group has a result_callback for subcommand results.")

    def edit(read, write):
        src = read(CORE)
        src = se.add_parameter(src, "Command.__init__", f"{pre}: cabc.Sequence[t.Callable[..., t.Any]] = ()")
        src = se.add_parameter(src, "Command.__init__", f"{post}: cabc.Sequence[t.Callable[..., t.Any]] = ()")
        src = se.insert_after(src, "Command.__init__", "self.deprecated = deprecated", f"""
            self.{pre} = tuple({pre})
            self.{post} = tuple({post})

            for hook in (*self.{pre}, *self.{post}):
                if not callable(hook):
                    raise TypeError(f"Command hooks must be callable, got {{hook!r}}.")
            """)
        src = se.replace_statement(src, "Command.invoke", "if self.callback is not None:", f"""
            for hook in self.{pre}:
                hook(ctx)

            result: t.Any = None

            if self.callback is not None:
                result = ctx.invoke(self.callback, **ctx.params)

            for hook in self.{post}:
                replacement = hook(ctx, result)

                if replacement is not None:
                    result = replacement

            return result
            """)
        write(CORE, src)

    tests = HEADER + _code(f"""

    def call(cmd, args=()):
        return cmd.main(list(args), standalone_mode=False)


    def test_stored_as_tuples():
        \"\"\"AC-1\"\"\"
        a, b = (lambda ctx: None), (lambda ctx, r: None)
        cmd = click.Command("c", {pre}=[a], {post}=[b])
        assert cmd.{pre} == (a,)
        assert cmd.{post} == (b,)
        assert click.Command("c").{pre} == ()
        assert click.Command("c").{post} == ()


    @pytest.mark.parametrize("name", ["{pre}", "{post}"])
    def test_non_callable_rejected(name):
        \"\"\"AC-2\"\"\"
        assert getattr(click.Command("c", **{{name: []}}), name) == ()
        with pytest.raises(TypeError):
            click.Command("c", **{{name: [3]}})


    def test_before_hooks_run_first_with_context():
        \"\"\"AC-3\"\"\"
        events = []

        @click.command("tool", {pre}=[lambda ctx: events.append(("one", ctx.info_name)),
                                      lambda ctx: events.append(("two", ctx.params["n"]))])
        @click.option("--n", default=4)
        def cli(n):
            events.append("callback")

        result = CliRunner().invoke(cli, [], prog_name="tool")
        assert result.exit_code == 0, result.output
        assert events == [("one", "tool"), ("two", 4), "callback"]


    def test_after_hooks_replace_and_chain():
        \"\"\"AC-4\"\"\"
        seen = []

        def first(ctx, result):
            seen.append((ctx.info_name, result))
            return result + 1

        def keep(ctx, result):
            seen.append(("keep", result))

        def double(ctx, result):
            return result * 2

        @click.command("tool", {post}=[first, keep, double])
        def cli():
            return 10

        assert cli.main([], standalone_mode=False, prog_name="tool") == 22
        assert seen == [("tool", 10), ("keep", 11)]


    @pytest.mark.parametrize("value", [0, "", False])
    def test_falsy_replacement_is_used(value):
        \"\"\"AC-4\"\"\"
        @click.command({post}=[lambda ctx, r: value])
        def cli():
            return "original"

        assert call(cli) == value


    def test_result_without_hooks():
        \"\"\"AC-4\"\"\"
        cmd = click.Command("c", callback=lambda: 7, {pre}=[], {post}=[])
        assert call(cmd) == 7


    def test_after_hooks_skipped_when_callback_fails():
        \"\"\"AC-5\"\"\"
        ran = []

        @click.command({post}=[lambda ctx, r: ran.append(r)])
        def cli():
            raise RuntimeError("boom")

        with pytest.raises(RuntimeError, match="boom"):
            call(cli)
        assert ran == []


    def test_callback_skipped_when_before_hook_fails():
        \"\"\"AC-5\"\"\"
        ran = []

        def fail(ctx):
            ctx.fail("stop here")

        @click.command({pre}=[fail], {post}=[lambda ctx, r: ran.append("post")])
        def cli():
            ran.append("callback")

        result = CliRunner().invoke(cli, [])
        assert result.exit_code == 2
        assert "stop here" in result.output
        assert ran == []


    def test_without_callback():
        \"\"\"AC-6\"\"\"
        events = []
        cmd = click.Command("c", {pre}=[lambda ctx: events.append("pre")],
                            {post}=[lambda ctx, r: events.append(r) or "made"])
        assert call(cmd) == "made"
        assert events == ["pre", None]
    """)
    return cand, edit, tests


# ------------------------------------------------------------------ operator 4
COUNT_NAMES = [("min_count", "max_count"), ("at_least", "at_most"), ("min_occurrences", "max_occurrences")]


def op_option_count(v: dict):
    low, high = v["names"]
    cand = _candidate(
        slug=f"option-{high.replace('_', '-')}",
        title=f"Bound how often a repeatable option is given ({low}/{high})",
        category="parameter-cardinality",
        user_problem="Options declared with `multiple=True` accept any number of values, so limits need a "
                     "hand-written callback.",
        capability=f"Let a `multiple=True` option declare `{low}` and `{high}`.",
        specification=f"""
        `click.Option` gains `{low}` and `{high}` (both default `None`, stored as attributes of the same names).

        - Either may only be used with `multiple=True`; otherwise construction raises `TypeError`.
        - A negative bound, or `{low}` greater than `{high}`, raises `ValueError`.
        - Parsing fails with a usage error naming the option when it receives fewer than `{low}` values
          (message contains `at least <n>`) or more than `{high}` values (message contains `at most <n>`).
        - The bounds are inclusive and apply to values from the command line, environment or default.
        - No check is made during resilient parsing (for example shell completion).
        """,
        criteria=[
            "Bounds are stored on the option and default to None.",
            "Using a bound without multiple=True raises TypeError.",
            "Negative or inverted bounds raise ValueError.",
            "Too few values is a usage error that says `at least n`.",
            "Too many values is a usage error that says `at most n`.",
            "Bounds are inclusive and also apply to defaults; resilient parsing skips the check.",
        ],
        edge_cases=["zero values", "equal bounds", "only one bound", "resilient parsing"],
        files=[CORE], symbols=["click.core.Option", "click.core.Option.__init__", "click.core.Option.process_value"],
        api=[{"kind": "parameter", "owner": "click.core.Option.__init__", "name": low},
             {"kind": "parameter", "owner": "click.core.Option.__init__", "name": high}],
        terms=[low.split("_")[-1], high.split("_")[-1], "bound"],
        surface=[f"Option({low}=)", f"Option({high}=)"], interactions=["multiple", "BadParameter", "default"],
        scenarios=["lower bound", "upper bound", "construction validation", "resilient parsing"],
        existing="Parameter.nargs fixes the number of values per occurrence, not the number of occurrences.")

    def edit(read, write):
        src = read(CORE)
        src = se.add_parameter(src, "Option.__init__", f"{low}: int | None = None")
        src = se.add_parameter(src, "Option.__init__", f"{high}: int | None = None")
        src = se.insert_after(src, "Option.__init__", "self.hidden = hidden", f"""
            self.{low} = {low}
            self.{high} = {high}

            if ({low} is not None or {high} is not None) and not self.multiple:
                raise TypeError("{low} and {high} require multiple=True.")

            if ({low} is not None and {low} < 0) or ({high} is not None and {high} < 0):
                raise ValueError("{low} and {high} must not be negative.")

            if {low} is not None and {high} is not None and {low} > {high}:
                raise ValueError("{low} must not be greater than {high}.")
            """)
        src = se.insert_before(src, "Option.process_value", "return super().process_value(", f"""
            countable = value is UNSET or isinstance(value, (list, tuple))

            if self.multiple and countable and not ctx.resilient_parsing:
                count = 0 if value is UNSET else len(value)

                if self.{low} is not None and count < self.{low}:
                    raise BadParameter(
                        f"expected at least {{self.{low}}} values, got {{count}}.", ctx=ctx, param=self
                    )

                if self.{high} is not None and count > self.{high}:
                    raise BadParameter(
                        f"expected at most {{self.{high}}} values, got {{count}}.", ctx=ctx, param=self
                    )
            """)
        write(CORE, src)

    tests = HEADER + _code(f"""

    def build(**attrs):
        @click.command()
        @click.option("--tag", multiple=True, **attrs)
        def cli(tag):
            click.echo(",".join(tag))

        return cli


    def run(cli, n, **kw):
        args = []
        for i in range(n):
            args += ["--tag", f"t{{i}}"]
        return CliRunner().invoke(cli, args, **kw)


    def test_stored_and_default():
        \"\"\"AC-1\"\"\"
        opt = click.Option(["--tag"], multiple=True, {low}=1, {high}=3)
        assert (opt.{low}, opt.{high}) == (1, 3)
        plain = click.Option(["--tag"], multiple=True)
        assert (plain.{low}, plain.{high}) == (None, None)
        assert click.Option(["--one"]).{high} is None


    @pytest.mark.parametrize("attrs", [{{"{low}": 1}}, {{"{high}": 1}}])
    def test_requires_multiple(attrs):
        \"\"\"AC-2\"\"\"
        click.Option(["--tag"], multiple=True, **attrs)
        with pytest.raises(TypeError):
            click.Option(["--tag"], **attrs)


    @pytest.mark.parametrize("attrs", [{{"{low}": -1}}, {{"{high}": -1}}])
    def test_negative_rejected(attrs):
        \"\"\"AC-3\"\"\"
        with pytest.raises(ValueError):
            click.Option(["--tag"], multiple=True, **attrs)


    def test_inverted_rejected_and_zero_allowed():
        \"\"\"AC-3\"\"\"
        with pytest.raises(ValueError):
            click.Option(["--tag"], multiple=True, {low}=3, {high}=2)
        assert click.Option(["--tag"], multiple=True, {low}=0, {high}=0).{high} == 0


    @pytest.mark.parametrize("given", [0, 1])
    def test_too_few(given):
        \"\"\"AC-4\"\"\"
        result = run(build({low}=2), given)
        assert result.exit_code == 2
        assert "at least 2" in result.output
        assert "--tag" in result.output


    def test_too_many():
        \"\"\"AC-5\"\"\"
        result = run(build({high}=2), 3)
        assert result.exit_code == 2
        assert "at most 2" in result.output
        assert "--tag" in result.output


    @pytest.mark.parametrize("given", [1, 2, 3])
    def test_inclusive_range(given):
        \"\"\"AC-6\"\"\"
        result = run(build({low}=1, {high}=3), given)
        assert result.exit_code == 0, result.output
        assert result.output == ",".join(f"t{{i}}" for i in range(given)) + "\\n"


    def test_environment_values_are_checked():
        \"\"\"AC-6\"\"\"
        cli = build({high}=1, envvar="PRISM_TAGS")
        result = CliRunner().invoke(cli, [], env={{"PRISM_TAGS": "a b"}})
        assert result.exit_code == 2
        assert "at most 1" in result.output


    def test_default_is_checked():
        \"\"\"AC-6\"\"\"
        result = run(build({high}=1, default=("a", "b")), 0)
        assert result.exit_code == 2
        assert "at most 1" in result.output


    def test_resilient_parsing_skips_check():
        \"\"\"AC-6\"\"\"
        ctx = build({low}=2).make_context("cli", [], resilient_parsing=True)
        assert ctx.params["tag"] == ()
    """)
    return cand, edit, tests


# ------------------------------------------------------------------ operator 5
ATTEMPT_NAMES = ["attempts", "max_attempts", "retry_limit"]


def op_confirm_attempts(v: dict):
    kw = v["name"]
    cand = _candidate(
        slug=f"confirm-{kw.replace('_', '-')}",
        title=f"Limit invalid answers in click.confirm with `{kw}`",
        category="interactive-prompting",
        user_problem="`click.confirm` repeats forever on unrecognised input, which hangs scripts that feed it "
                     "unexpected text.",
        capability=f"Let `click.confirm` stop after a chosen number of invalid answers using `{kw}`.",
        specification=f"""
        `click.confirm` gains `{kw}` (default `None`, meaning unlimited as today).

        - A value below 1 raises `ValueError` before anything is prompted.
        - Each unrecognised answer prints the existing `Error: invalid input` message. When the number of
          invalid answers reaches `{kw}`, `click.Abort` is raised instead of prompting again.
        - A recognised answer (or an empty answer when there is a default) within the limit is returned
          as before, including the behaviour of `abort=True`.
        - The error messages respect `err=True` as before.
        """,
        criteria=[
            "Without the argument, prompting repeats until a valid answer.",
            "A limit below 1 raises ValueError without prompting.",
            "Abort is raised on exactly the n-th invalid answer.",
            "A valid answer within the limit is returned normally.",
            "abort=True and defaults keep working with the limit.",
        ],
        edge_cases=["limit of 1", "empty answer with default None", "abort=True"],
        files=[TERMUI], symbols=["click.termui.confirm"],
        api=[{"kind": "parameter", "owner": "click.termui.confirm", "name": kw}],
        terms=[kw.split("_")[0], "invalid", "limit"],
        surface=[f"confirm({kw}=)"], interactions=["Abort", "stdin"],
        scenarios=["limit reached", "valid answer", "validation", "abort flag"],
        existing="click.confirm loops until the answer is recognised.")

    def edit(read, write):
        src = read(TERMUI)
        src = se.add_parameter(src, "confirm", f"{kw}: int | None = None")
        src = se.insert_before(src, "confirm", "prompt = _build_prompt(", f"""
            if {kw} is not None and {kw} < 1:
                raise ValueError("{kw} must be at least 1.")

            rejected = 0
            """)
        src = se.insert_after(src, "confirm", "echo(_(\"Error: invalid input\")", f"""
            rejected += 1

            if {kw} is not None and rejected >= {kw}:
                raise Abort()
            """)
        write(TERMUI, src)

    tests = HEADER + _code(f"""

    def run(text, **kw):
        @click.command()
        def cli():
            click.echo("answer=" + str(click.confirm("Go", **kw)))

        return CliRunner().invoke(cli, [], input=text)


    def errors(result):
        return result.output.count("Error: invalid input")


    def test_unlimited_by_default():
        \"\"\"AC-1\"\"\"
        result = run("a\\nb\\nc\\nd\\ny\\n", **{{"{kw}": None}})
        assert result.exit_code == 0, result.output
        assert errors(result) == 4
        assert "answer=True" in result.output


    @pytest.mark.parametrize("bad", [0, -2])
    def test_limit_below_one(bad):
        \"\"\"AC-2\"\"\"
        result = run("y\\n", **{{"{kw}": bad}})
        assert isinstance(result.exception, ValueError)
        assert "Go" not in result.output


    @pytest.mark.parametrize("limit", [1, 2, 3])
    def test_abort_on_nth_invalid(limit):
        \"\"\"AC-3\"\"\"
        result = run("zz\\n" * limit + "y\\n", **{{"{kw}": limit}})
        assert result.exit_code == 1
        assert "Aborted!" in result.output
        assert "answer=" not in result.output
        assert errors(result) == limit


    @pytest.mark.parametrize("limit", [2, 3])
    def test_valid_answer_within_limit(limit):
        \"\"\"AC-4\"\"\"
        result = run("zz\\n" * (limit - 1) + "n\\n", **{{"{kw}": limit}})
        assert result.exit_code == 0, result.output
        assert "answer=False" in result.output
        assert errors(result) == limit - 1


    def test_limit_one_valid_first_answer():
        \"\"\"AC-4\"\"\"
        result = run("y\\n", **{{"{kw}": 1}})
        assert result.exit_code == 0, result.output
        assert "answer=True" in result.output


    def test_default_and_abort_flag():
        \"\"\"AC-5\"\"\"
        assert "answer=True" in run("\\n", default=True, **{{"{kw}": 1}}).output
        refused = run("n\\n", abort=True, **{{"{kw}": 3}})
        assert refused.exit_code == 1
        assert "answer=" not in refused.output


    def test_empty_answer_without_default_counts():
        \"\"\"AC-5\"\"\"
        result = run("\\n\\ny\\n", default=None, **{{"{kw}": 2}})
        assert result.exit_code == 1
        assert errors(result) == 2
    """)
    return cand, edit, tests


# ------------------------------------------------------------------ operator 6
ORDER_NAMES = ["command_order", "listing_order", "pinned_commands"]


def op_command_order(v: dict):
    kw = v["name"]
    cand = _candidate(
        slug=f"group-{kw.replace('_', '-')}",
        title=f"Choose which subcommands a group lists first ({kw})",
        category="command-discovery",
        user_problem="Groups always list subcommands alphabetically, so the most important command can end up "
                     "at the bottom of `--help`.",
        capability=f"Let a group declare `{kw}`, names that are listed first in the given order.",
        specification=f"""
        `click.Group` gains `{kw}`, a sequence of subcommand names (default empty), stored as a tuple in
        an attribute of the same name.

        - Passing a plain string instead of a sequence raises `TypeError`.
        - A repeated name raises `ValueError`.
        - `Group.list_commands` returns the named commands that are registered, in the given order,
          followed by all other commands in alphabetical order. `--help` and shell completion follow it.
        - Names that are not registered are ignored, and may be registered later.
        - Without the argument the listing is alphabetical, as before.
        """,
        criteria=[
            "The names are stored as a tuple and default to empty.",
            "A plain string raises TypeError.",
            "Repeated names raise ValueError.",
            "Named commands come first in order, the rest alphabetically, with no duplicates.",
            "Unknown names are ignored until registered.",
            "Help output follows the same order; without names the order is alphabetical.",
        ],
        edge_cases=["unregistered name", "command added later", "no names"],
        files=[CORE], symbols=["click.core.Group", "click.core.Group.__init__", "click.core.Group.list_commands"],
        api=[{"kind": "parameter", "owner": "click.core.Group.__init__", "name": kw}],
        terms=[kw.split("_")[0], "first", "alphabetical"],
        surface=[f"Group({kw}=)", f"Group.{kw}"], interactions=["help listing", "shell completion"],
        scenarios=["ordering", "validation", "late registration", "help output"],
        existing="Group.list_commands returns sorted(self.commands).")

    def edit(read, write):
        src = read(CORE)
        src = se.add_parameter(src, "Group.__init__", f"{kw}: cabc.Sequence[str] = ()")
        src = se.insert_after(src, "Group.__init__", "self.chain = chain", f"""
            if isinstance({kw}, str):
                raise TypeError("{kw} must be a sequence of names, not a string.")

            self.{kw} = tuple({kw})

            if len(set(self.{kw})) != len(self.{kw}):
                raise ValueError("{kw} contains a repeated name.")
            """)
        src = se.replace_statement(src, "Group.list_commands", "return sorted(self.commands)", f"""
            first = [name for name in self.{kw} if name in self.commands]
            rest = sorted(name for name in self.commands if name not in first)
            return first + rest
            """)
        write(CORE, src)

    tests = HEADER + _code(f"""

    def build(**attrs):
        group = click.Group("g", **attrs)
        for name in ["delta", "alpha", "charlie", "bravo"]:
            group.add_command(click.Command(name))
        return group


    def listed(group):
        return group.list_commands(click.Context(group))


    def test_stored_as_tuple():
        \"\"\"AC-1\"\"\"
        assert click.Group("g", {kw}=["b", "a"]).{kw} == ("b", "a")
        assert click.Group("g").{kw} == ()


    def test_string_rejected():
        \"\"\"AC-2\"\"\"
        assert click.Group("g", {kw}=["alpha"]).{kw} == ("alpha",)
        with pytest.raises(TypeError):
            click.Group("g", {kw}="alpha")


    def test_repeated_name_rejected():
        \"\"\"AC-3\"\"\"
        with pytest.raises(ValueError):
            click.Group("g", {kw}=["a", "b", "a"])


    def test_named_first_then_alphabetical():
        \"\"\"AC-4\"\"\"
        group = build({kw}=["charlie", "alpha"])
        assert listed(group) == ["charlie", "alpha", "bravo", "delta"]


    def test_unknown_ignored_then_picked_up():
        \"\"\"AC-5\"\"\"
        group = build({kw}=["zulu", "delta"])
        assert listed(group) == ["delta", "alpha", "bravo", "charlie"]
        group.add_command(click.Command("zulu"))
        assert listed(group) == ["zulu", "delta", "alpha", "bravo", "charlie"]


    def test_help_follows_order():
        \"\"\"AC-6\"\"\"
        result = CliRunner().invoke(build({kw}=["delta"]), ["--help"])
        assert result.exit_code == 0, result.output
        body = result.output.split("Commands:")[1]
        assert [x.split()[0] for x in body.strip().splitlines()] == ["delta", "alpha", "bravo", "charlie"]


    def test_shell_completion_follows_order():
        \"\"\"AC-6\"\"\"
        group = build({kw}=["delta"])
        items = group.shell_complete(click.Context(group), "")
        assert [i.value for i in items] == ["delta", "alpha", "bravo", "charlie"]


    def test_alphabetical_without_names():
        \"\"\"AC-6\"\"\"
        group = build()
        assert group.{kw} == ()
        assert listed(group) == ["alpha", "bravo", "charlie", "delta"]
    """)
    return cand, edit, tests


OPERATORS = {
    "type-checks": (op_type_checks,
                    [{"target": c, "name": n} for c in TYPE_TARGETS for n in ("checks", "validators", "constraints")]),
    "help-section": (op_help_section, [{"name": n} for n in HELP_SECTIONS]),
    "invoke-hooks": (op_invoke_hooks, [{"names": n} for n in HOOK_NAMES]),
    "option-count": (op_option_count, [{"names": n} for n in COUNT_NAMES]),
    "confirm-attempts": (op_confirm_attempts, [{"name": n} for n in ATTEMPT_NAMES]),
    "command-order": (op_command_order, [{"name": n} for n in ORDER_NAMES]),
}


def variant_space() -> dict[str, int]:
    return {name: len(variants) for name, (_, variants) in OPERATORS.items()}


def variant_key(operator: str, variant: dict) -> str:
    return operator + ":" + json.dumps(variant, sort_keys=True)


# Stored bundles that are deliberately not acceptable: a bug fix and an already-existing feature.
NEGATIVE_CONTROLS = ("choice-metavar-fix", "choice-ignore-case")


def load_ledger(path: Path) -> set[str]:
    return set(json.loads(path.read_text(encoding="utf-8"))) if path.exists() else set()


def record(path: Path, synthesis: dict) -> None:
    keys = load_ledger(path) | {variant_key(synthesis["operator"], synthesis["variant"])}
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(sorted(keys), indent=2) + "\n", encoding="utf-8")


def synthesize(repo_path: Path, sha: str, out_dir: Path, seed: int, used: set[str] | None = None,
               log=None) -> list[str]:
    """Write one candidate bundle per operator into `out_dir`; returns the variant keys used.

    Variants listed in `used` are skipped, so repeated batches keep producing new tasks
    until an operator's variants run out.
    """
    rng = random.Random(seed)
    used = used or set()
    out_dir.mkdir(parents=True, exist_ok=True)
    names = list(OPERATORS)
    rng.shuffle(names)
    produced = []
    for priority, name in enumerate(names, 1):
        build, variants = OPERATORS[name]
        fresh = [v for v in variants if variant_key(name, v) not in used]
        if not fresh:
            if log:
                log("warning", f"operator {name}: all {len(variants)} variants already used")
            continue
        variant = rng.choice(fresh)
        cand, edit, tests = build(variant)
        wt = export_worktree(repo_path, sha)
        try:
            def read(rel):
                return (wt / rel).read_text(encoding="utf-8")

            def write(rel, text):
                (wt / rel).write_bytes(text.encode("utf-8"))

            edit(read, write)
            patch = git(["diff", "--no-color", "--no-ext-diff"], cwd=wt).stdout
        except se.AnchorError as e:
            if log:
                log("warning", f"operator {name}: cannot apply to this commit: {e}")
            continue
        finally:
            remove_tree(wt)
        cand["priority"] = priority
        cand["synthesis"] = {"operator": name, "variant": variant, "seed": seed}
        cand["authored_by"] = {"kind": "operator-synthesizer",
                               "note": "Assembled at run time by a PRISM operator; no language model is called. "
                                       "The operators were written with Claude Code."}
        d = out_dir / cand["slug"]
        d.mkdir(parents=True, exist_ok=True)
        (d / "candidate.json").write_text(json.dumps(cand, indent=2) + "\n", encoding="utf-8", newline="\n")
        (d / "reference.patch").write_bytes(patch.encode("utf-8"))
        (d / f"test_prism_{cand['slug'].replace('-', '_')}.py").write_text(tests, encoding="utf-8", newline="\n")
        produced.append(variant_key(name, variant))
        if log:
            log("info", f"synthesized {cand['slug']} (operator {name}, variant {variant})")
    return produced
