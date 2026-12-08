# Post-conversion constraints on click.Path

You are working in a checkout of `pallets/click` (https://github.com/pallets/click) in `/app/repo`. The library is installed in
editable mode with `pytest`; its test suite lives in `tests/` and is run with `python -m pytest tests`.
Implement the new feature described below in the library source under `src/click/`.

## Why

Rules that depend on the converted value of a `click.Path` currently need a callback repeated on every option that uses the type.

## What to build

Let `click.Path` carry its own list of constraints that run on the converted value.

## Specification

`click.Path` gains a keyword argument `constraints` (default: none).

- `constraints` is one callable or an iterable of callables. The instance stores them as a tuple in `.constraints`.
- Anything that is not callable raises `TypeError` when the type is constructed.
- After the normal conversion succeeds, each callable is called in order with the converted value.
- A callable returns `None` to accept the value, or a string describing the problem. The first string
  returned makes conversion fail with that exact message, reported as a normal Click usage error for
  the parameter, and later callables are not called.
- Callables are not called when conversion itself fails, or when there is no value (`None`).
- The converted value is passed on unchanged when every callable accepts it.

## Acceptance criteria

- A single callable or an iterable is accepted and stored as a tuple in `.constraints`.
- A non-callable entry raises TypeError at construction.
- Callables receive the converted value in order and accepted values are unchanged.
- The first returned string fails conversion with that message and stops later callables.
- Callables are not called for a missing value or a failed conversion.

## Edge cases to handle

- no value supplied
- several callables
- default behaviour without the argument

## Rules

- Implement the feature in the library source; do not edit or delete existing tests.
- Existing behaviour must keep working: the project's existing test suite must still pass unchanged.
- Keep the change focused, follow the project's style, and do not add new third-party dependencies.
- No network access or credentials are needed for this task.
