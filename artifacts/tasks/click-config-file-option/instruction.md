# config_option: load defaults from a file

You are working in a checkout of `pallets/click` (https://github.com/pallets/click) in `/app/repo`. The library is installed in
editable mode with `pytest`; its test suite lives in `tests/` and is run with `python -m pytest tests`.
Implement the new feature described below in the library source under `src/click/`.

## Why

Users want `tool --config settings.json` to supply option defaults, including per-subcommand sections. Click has `default_map` but nothing that loads it from a file.

## What to build

Add a pre-configured eager `--config FILE` option decorator that merges a configuration file into `Context.default_map`.

## Specification

Add the decorator `click.config_option(*param_decls, loader=None, **kwargs)` (defined in `click.decorators`, exported as `click.config_option`).

**Behaviour**
- Default declaration is `--config`; explicit `param_decls` replace it. It is built on `click.option` with these defaults (all overridable through kwargs): `type=click.Path(exists=True, dir_okay=False)`, `metavar="FILE"`, `expose_value=False`, `is_eager=True`, `help="Read default option values from this file."`.
- When the option is given, the file is loaded **before any other non-eager option is processed**, regardless of its position on the command line, and the resulting mapping is merged into `ctx.default_map`. Keys are parameter names; a nested mapping holds defaults for the subcommand of that name (standard `default_map` semantics).
- Merge rule: nested mappings merge recursively; other values from the file replace existing `default_map` values; keys not in the file are kept. The original mapping object is not mutated.
- Effective precedence, highest first: command line, environment variables, configuration file, option defaults. (Values already in `context_settings["default_map"]` rank below the file.)
- `loader` is an optional callable taking the path (str) and returning a mapping. The default loader reads UTF-8 JSON.
- Failures are usage errors (`click.BadParameter` on the config option, exit code 2): an exception raised by the loader gives `Could not load configuration from '<path>': <error>`; a non-mapping result gives `Configuration in '<path>' must be a mapping of option names to values.`
- Unknown keys are ignored. When the option is not given, `ctx.default_map` is left untouched (still `None` if it was `None`). Nothing is done while `ctx.resilient_parsing` is true.
- Loading JSON must happen lazily: importing Click must not import `json`.

## Acceptance criteria

- Config keys supply option defaults by parameter name.
- Precedence is command line > environment > config file > option default.
- Nested mappings configure subcommands and do not leak to others.
- A custom loader and custom option names are supported.
- Loader failures, bad JSON, non-mapping content and missing files are usage errors with specified messages.
- Without the option, default_map is untouched.
- File values merge over an existing default_map without dropping other keys.
- The option renders as `--config FILE` in help and is not passed to the callback.

## Edge cases to handle

- option placed after other options
- unknown keys
- loader raising
- nested subcommand tables
- existing default_map

## Rules

- Implement the feature in the library source; do not edit or delete existing tests.
- Existing behaviour must keep working: the project's existing test suite must still pass unchanged.
- Keep the change focused, follow the project's style, and do not add new third-party dependencies.
- No network access or credentials are needed for this task.
