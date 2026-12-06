# Duration parameter type (click.DURATION)

You are working in a checkout of `pallets/click` (https://github.com/pallets/click) in `/app/repo`. The library is installed in
editable mode with `pytest`; its test suite lives in `tests/` and is run with `python -m pytest tests`.
Implement the new feature described below in the library source under `src/click/`.

## Why

Timeouts and intervals are usually typed as `30s`, `5m` or `1h30m`, but Click only has numeric types, forcing every CLI to re-implement duration parsing.

## What to build

Add a built-in parameter type that parses human-friendly durations into `datetime.timedelta`, with optional bounds and automatic inference for `timedelta`.

## Specification

Add a duration parameter type to Click.

**API**
- `click.Duration(min=None, max=None)`, a `click.ParamType` subclass with `name = "duration"`, and the module-level instance `click.DURATION = Duration()`. Both are exported from the top-level `click` package (and defined in `click.types`).
- `min` / `max` are optional `datetime.timedelta` bounds, inclusive.
- `repr(click.DURATION)` is `"DURATION"`; for a bounded instance it is `Duration(min=..., max=...)`.
- `to_info_dict()` additionally contains `"min"` and `"max"` as seconds (float) or `None`.
- `click.types.convert_type(datetime.timedelta)` returns `click.DURATION`, so `type=timedelta` and a `timedelta` default select it automatically.

**Parsing**
- A duration is one or more `<number><unit>` terms, optionally separated by whitespace; surrounding whitespace is ignored. Units (case-insensitive): `w`, `d`, `h`, `m` (minutes), `s`, `ms`. Numbers are non-negative integers or decimals (`1.5h`).
- A bare number with no unit (`90`, `1.5`) is a count of seconds and must be the only term.
- Each unit may appear at most once. Anything else (empty/blank text, unknown units, negative numbers, a trailing number without a unit like `1h30`, repeated units) fails with `BadParameter` whose message is `<repr of the value> is not a valid duration.`
- Fractions are interpreted exactly (not through binary floating point) and rounded half up to whole microseconds.
- A `timedelta` value passed to `convert` (for example a default) is accepted unchanged; bounds apply to it too.
- Bounds: a shorter value fails with a message containing `is shorter than the minimum duration of <min>`, a longer one with `is longer than the maximum duration of <max>` (`<min>`/`<max>` are the `str()` of the timedelta).
- Importing Click must not import any additional standard-library modules beyond `re` and `datetime` for this feature.

## Acceptance criteria

- Numbers with w/d/h/m/s/ms units and bare seconds parse to the exact timedelta.
- Units are case-insensitive and whitespace is tolerated.
- Malformed values raise BadParameter with 'is not a valid duration'.
- min/max bounds are inclusive and produce minimum/maximum messages.
- timedelta values pass through convert unchanged and are bounds-checked.
- type=timedelta and timedelta defaults infer the duration type.
- Public names, repr, name and info dict are exposed as specified.

## Edge cases to handle

- fractional values without float error
- repeated units
- bare number plus unit mix
- negative durations
- zero duration

## Rules

- Implement the feature in the library source; do not edit or delete existing tests.
- Existing behaviour must keep working: the project's existing test suite must still pass unchanged.
- Keep the change focused, follow the project's style, and do not add new third-party dependencies.
- No network access or credentials are needed for this task.
