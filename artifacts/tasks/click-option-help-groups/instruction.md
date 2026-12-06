# help_group sections for options in --help

You are working in a checkout of `pallets/click` (https://github.com/pallets/click) in `/app/repo`. The library is installed in
editable mode with `pytest`; its test suite lives in `tests/` and is run with `python -m pytest tests`.
Implement the new feature described below in the library source under `src/click/`.

## Why

Commands with many options produce one long, flat `Options:` list. Authors want to cluster related options (for example `Network`, `Advanced`) under their own headings.

## What to build

Allow an option to declare a `help_group`, rendering it in a separate titled section of the help page.

## Specification

Add a `help_group` parameter to `click.Option`.

**API**
- `click.Option(..., help_group=None)` (and therefore `@click.option(..., help_group="Network")`). The value is exposed as the attribute `Option.help_group` (`None` by default).
- `help_group` must be a non-blank string; an empty or whitespace-only string raises `ValueError` at construction.

**Behaviour (help output only)**
- Options without a `help_group` (and the automatic `--help` option) stay in the existing `Options:` section, rendered exactly as before.
- Each distinct `help_group` title produces its own section titled `<title>:` containing that group's options in parameter order, rendered with the same formatting as the `Options` section.
- The `Options:` section comes first; grouped sections follow ordered by the position of their first option in the command's parameter list (declaration order, not alphabetical).
- Hidden options are never listed. A section that would contain no visible option is omitted entirely, and an `Options:` section with no visible options is omitted as well.
- Titles are case-sensitive: `net` and `Net` are different sections.
- Grouping must not change parsing, defaults or any other behaviour; `Option.to_info_dict()` must remain unchanged.

## Acceptance criteria

- Options with help_group are listed in a section titled with that group.
- Ungrouped options and --help remain in the default Options section.
- Sections are ordered Options first, then groups by first declaration, not alphabetically.
- Hidden options never render and sections without visible options are dropped.
- When every option is grouped there is no Options section.
- help_group is exposed as an attribute, defaults to None, and blank titles raise ValueError.

## Edge cases to handle

- all options grouped
- hidden-only group
- titles differing by case
- group + show_default
- decorator order

## Rules

- Implement the feature in the library source; do not edit or delete existing tests.
- Existing behaviour must keep working: the project's existing test suite must still pass unchanged.
- Keep the change focused, follow the project's style, and do not add new third-party dependencies.
- No network access or credentials are needed for this task.
