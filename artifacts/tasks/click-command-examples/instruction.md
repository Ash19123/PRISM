# Structured 'Examples' section in command help

You are working in a checkout of `pallets/click` (https://github.com/pallets/click) in `/app/repo`. The library is installed in
editable mode with `pytest`; its test suite lives in `tests/` and is run with `python -m pytest tests`.
Implement the new feature described below in the library source under `src/click/`.

## Why

To show a block titled 'Examples' in `--help` today it has to be squeezed into the epilog, where Click rewraps it and aligns nothing.

## What to build

Let a command declare `examples` entries that render as their own aligned help section.

## Specification

`click.Command` (and therefore `Group` and the `@click.command` decorator) gains `examples`, default none.

- It is a sequence of `(term, description)` pairs, stored as a list of tuples in `.examples`.
- An entry that does not have exactly two items, or whose term is an empty string, raises `ValueError`
  when the command is constructed.
- When there is at least one entry, `--help` shows a section titled `Examples` listing the pairs as a
  two-column definition list in the given order.
- The section appears after `Options` (and after `Commands` for a group) and before the epilog.
- Without entries the help output is exactly what it was before.

## Acceptance criteria

- Entries are stored as a list of tuples in `.examples` and default to an empty list.
- Entries of the wrong length or with an empty term raise ValueError.
- Help shows a section titled `Examples` with each term and description in order.
- The section is placed after Options/Commands and before the epilog.
- Help output is unchanged when there are no entries.

## Edge cases to handle

- group with subcommands
- no entries
- empty sequence

## Rules

- Implement the feature in the library source; do not edit or delete existing tests.
- Existing behaviour must keep working: the project's existing test suite must still pass unchanged.
- Keep the change focused, follow the project's style, and do not add new third-party dependencies.
- No network access or credentials are needed for this task.
