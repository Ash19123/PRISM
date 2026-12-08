# Bound how often a repeatable option is given (at_least/at_most)

You are working in a checkout of `pallets/click` (https://github.com/pallets/click) in `/app/repo`. The library is installed in
editable mode with `pytest`; its test suite lives in `tests/` and is run with `python -m pytest tests`.
Implement the new feature described below in the library source under `src/click/`.

## Why

Options declared with `multiple=True` accept any number of values, so limits need a hand-written callback.

## What to build

Let a `multiple=True` option declare `at_least` and `at_most`.

## Specification

`click.Option` gains `at_least` and `at_most` (both default `None`, stored as attributes of the same names).

- Either may only be used with `multiple=True`; otherwise construction raises `TypeError`.
- A negative bound, or `at_least` greater than `at_most`, raises `ValueError`.
- Parsing fails with a usage error naming the option when it receives fewer than `at_least` values
  (message contains `at least <n>`) or more than `at_most` values (message contains `at most <n>`).
- The bounds are inclusive and apply to values from the command line, environment or default.
- No check is made during resilient parsing (for example shell completion).

## Acceptance criteria

- Bounds are stored on the option and default to None.
- Using a bound without multiple=True raises TypeError.
- Negative or inverted bounds raise ValueError.
- Too few values is a usage error that says `at least n`.
- Too many values is a usage error that says `at most n`.
- Bounds are inclusive and also apply to defaults; resilient parsing skips the check.

## Edge cases to handle

- zero values
- equal bounds
- only one bound
- resilient parsing

## Rules

- Implement the feature in the library source; do not edit or delete existing tests.
- Existing behaviour must keep working: the project's existing test suite must still pass unchanged.
- Keep the change focused, follow the project's style, and do not add new third-party dependencies.
- No network access or credentials are needed for this task.
