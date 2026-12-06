# Command aliases for click.Group

You are working in a checkout of `pallets/click` (https://github.com/pallets/click) in `/app/repo`. The library is installed in
editable mode with `pytest`; its test suite lives in `tests/` and is run with `python -m pytest tests`.
Implement the new feature described below in the library source under `src/click/`.

## Why

CLI authors want short or legacy names (for example `d` or `dep` for `deploy`) without registering duplicate commands that clutter `--help`. Today the only route is a custom Group subclass (documented as a recipe).

## What to build

Let a subcommand be registered with one or more aliases that resolve to the same command, are shown next to the command in help, and never appear as separate commands.

## Specification

Add alias support to `click.Group`.

**API**
- `Group.add_command(cmd, name=None, *, aliases=None)` gains a keyword-only `aliases` argument (any iterable of strings).
- `@group.command(..., aliases=[...])` and `@group.group(..., aliases=[...])` accept the same `aliases` keyword and register the new command/group with those aliases.
- `Group.aliases` is a plain `dict[str, str]` mapping each alias to the exported name of the command it refers to (empty by default).

**Behaviour**
- Invoking the group with an alias runs the same command as its canonical name.
- `Group.get_command(ctx, alias)` returns the registered command. `Group.list_commands(ctx)` and `Group.commands` contain canonical names only.
- In the group's help, the `Commands` section shows a command that has aliases as `name (alias1, alias2)`, in registration order of the aliases, with the usual short help. Aliases never get their own row. Commands without aliases render exactly as before. Hidden commands stay hidden together with their aliases.
- When a command is reached through an alias, the context reports the canonical name: `ctx.info_name`, the parent's `ctx.invoked_subcommand` and `ctx.command_path` all use the canonical name.
- Registration is validated before anything is changed. Raise `ValueError` if an alias is empty, equals the command's own name, is repeated within the list, or is already used as the name or alias of another command in the group. A rejected registration must leave the group exactly as it was.
- Unknown commands keep producing the existing `No such command` error.

## Acceptance criteria

- Invoking a subcommand via any alias runs the same command as its canonical name.
- Group.get_command resolves aliases to the registered command object.
- Group.list_commands and Group.commands exclude aliases.
- Help output shows `name (alias, ...)` next to the command and never lists an alias as its own command.
- ctx.info_name, ctx.parent.invoked_subcommand and ctx.command_path use the canonical name when an alias was typed.
- Empty, self-named, duplicate or conflicting aliases raise ValueError and leave the group untouched.
- Nested groups (`@group.group(aliases=...)`) and `add_command(..., aliases=...)` support aliases; hidden commands hide their aliases.

## Edge cases to handle

- alias equal to another command's name
- same alias twice in one list
- alias on a nested group
- hidden command with aliases
- unknown command error unchanged

## Rules

- Implement the feature in the library source; do not edit or delete existing tests.
- Existing behaviour must keep working: the project's existing test suite must still pass unchanged.
- Keep the change focused, follow the project's style, and do not add new third-party dependencies.
- No network access or credentials are needed for this task.
