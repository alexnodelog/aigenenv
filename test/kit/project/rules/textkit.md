# textkit

A small Python library with no user interface. Order of precedence:
`GLOBAL_RULES.md → rules/textkit.md → entry file → current task`.

## 1. Stack

| Category | Default | Prohibited |
|---|---|---|
| Language | Python 3.12 or newer | — |
| Packaging | uv, `uv.lock` committed | pip, Poetry, Conda |
| Test | pytest | unittest classes |

A new runtime or development dependency is a decision for the human (GLOBAL_RULES §4).

## 2. Layout

`src/textkit/` holds the functions, `tests/` their tests.

## 3. Checks

`uv run pytest`
