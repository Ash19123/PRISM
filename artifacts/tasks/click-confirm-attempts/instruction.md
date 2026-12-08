# Limit invalid answers in click.confirm with `attempts`

You are working in a checkout of `pallets/click` (https://github.com/pallets/click) in `/app/repo`. The library is installed in
editable mode with `pytest`; its test suite lives in `tests/` and is run with `python -m pytest tests`.
Implement the new feature described below in the library source under `src/click/`.

## Why

`click.confirm` repeats forever on unrecognised input, which hangs scripts that feed it unexpected text.

## What to build

Let `click.confirm` stop after a chosen number of invalid answers using `attempts`.

## Specification

`click.confirm` gains `attempts` (default `None`, meaning unlimited as today).

- A value below 1 raises `ValueError` before anything is prompted.
- Each unrecognised answer prints the existing `Error: invalid input` message. When the number of
  invalid answers reaches `attempts`, `click.Abort` is raised instead of prompting again.
- A recognised answer (or an empty answer when there is a default) within the limit is returned
  as before, including the behaviour of `abort=True`.
- The error messages respect `err=True` as before.

## Acceptance criteria

- Without the argument, prompting repeats until a valid answer.
- A limit below 1 raises ValueError without prompting.
- Abort is raised on exactly the n-th invalid answer.
- A valid answer within the limit is returned normally.
- abort=True and defaults keep working with the limit.

## Edge cases to handle

- limit of 1
- empty answer with default None
- abort=True

## Rules

- Implement the feature in the library source; do not edit or delete existing tests.
- Existing behaviour must keep working: the project's existing test suite must still pass unchanged.
- Keep the change focused, follow the project's style, and do not add new third-party dependencies.
- No network access or credentials are needed for this task.
