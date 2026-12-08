# Choose which subcommands a group lists first (command_order)

You are working in a checkout of `pallets/click` (https://github.com/pallets/click) in `/app/repo`. The library is installed in
editable mode with `pytest`; its test suite lives in `tests/` and is run with `python -m pytest tests`.
Implement the new feature described below in the library source under `src/click/`.

## Why

Groups always list subcommands alphabetically, so the most important command can end up at the bottom of `--help`.

## What to build

Let a group declare `command_order`, names that are listed first in the given order.

## Specification

`click.Group` gains `command_order`, a sequence of subcommand names (default empty), stored as a tuple in
an attribute of the same name.

- Passing a plain string instead of a sequence raises `TypeError`.
- A repeated name raises `ValueError`.
- `Group.list_commands` returns the named commands that are registered, in the given order,
  followed by all other commands in alphabetical order. `--help` and shell completion follow it.
- Names that are not registered are ignored, and may be registered later.
- Without the argument the listing is alphabetical, as before.

## Acceptance criteria

- The names are stored as a tuple and default to empty.
- A plain string raises TypeError.
- Repeated names raise ValueError.
- Named commands come first in order, the rest alphabetically, with no duplicates.
- Unknown names are ignored until registered.
- Help output follows the same order; without names the order is alphabetical.

## Edge cases to handle

- unregistered name
- command added later
- no names

## Rules

- Implement the feature in the library source; do not edit or delete existing tests.
- Existing behaviour must keep working: the project's existing test suite must still pass unchanged.
- Keep the change focused, follow the project's style, and do not add new third-party dependencies.
- No network access or credentials are needed for this task.
