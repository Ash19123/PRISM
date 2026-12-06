# Declarative option conflicts (conflicts_with)

You are working in a checkout of `pallets/click` (https://github.com/pallets/click) in `/app/repo`. The library is installed in
editable mode with `pytest`; its test suite lives in `tests/` and is run with `python -m pytest tests`.
Implement the new feature described below in the library source under `src/click/`.

## Why

Options such as `--json` and `--yaml` are mutually incompatible, but Click offers no declarative way to express this; authors hand-write checks inside callbacks.

## What to build

Let an option declare other parameters it cannot be combined with and reject explicit combinations with a standard usage error.

## Specification

Add a `conflicts_with` parameter to `click.Option`.

**API**
- `click.Option(..., conflicts_with=None)` accepts a parameter *name* (str) or a sequence of names. It is stored as the tuple attribute `Option.conflicts_with` (`()` by default; a single string becomes a one-element tuple).
- An option listing its own name raises `TypeError` at construction.

**Behaviour**
- After a command's parameters have been processed, for every option with `conflicts_with`, if that option **and** a listed parameter were both explicitly provided, parsing fails with `click.UsageError` (exit code 2, usage line shown) with the message `Option <A> cannot be used together with <B>.` where `<A>`/`<B>` are each parameter's `get_error_hint(ctx)` (for example `'--json'`).
- "Explicitly provided" means the value's `ctx.get_parameter_source` is `COMMANDLINE` or `ENVIRONMENT`. Values from defaults, `default_map` or prompts never trigger a conflict.
- The check does not depend on the order of arguments on the command line, and conflicts are evaluated for each command (including subcommands) separately.
- Options are checked in parameter order and, for each option, its names in the order given; the first conflict found is reported.
- If a listed name does not match any parameter of the command, raise `TypeError` mentioning the unknown name when the command is parsed.
- The check is skipped during resilient parsing (shell completion).

## Acceptance criteria

- Using only one of two conflicting options is accepted.
- Providing both fails with exit code 2 and the exact message format.
- The outcome is independent of argument order.
- Values that only come from defaults do not count as provided.
- Environment-variable values count as provided.
- conflicts_with accepts a sequence and reports the first matching conflict.
- Self-conflict raises TypeError at construction; unknown names raise TypeError at parse time.

## Edge cases to handle

- env var + CLI
- multiple conflicts
- unknown parameter name
- subcommand scope
- default value present

## Rules

- Implement the feature in the library source; do not edit or delete existing tests.
- Existing behaviour must keep working: the project's existing test suite must still pass unchanged.
- Keep the change focused, follow the project's style, and do not add new third-party dependencies.
- No network access or credentials are needed for this task.
