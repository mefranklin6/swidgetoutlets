# Repository Guidelines

## Structure and Scope

This standalone Home Assistant integration supports outlet hosts, switching, power readings, and signal diagnostics. All installable files live in `custom_components/swidgetoutlets/`. `protocol.py` contains the Home Assistant-independent transport and immutable models; `runtime.py` manages the connection lifecycle. Platform modules expose only advertised outlet capabilities.

`tests/` uses synthetic fixtures and local servers. `docs/PROTOCOL.md` records manufacturer/documented and device-observed behavior. `PROVENANCE.md` records development sources; preserve its accuracy. Runtime code must not be imported from the older Swidget checkout.

## Commands

Use Linux or WSL2/Ubuntu and run `uv sync --locked`. Validate with:

- `uv run --locked ruff check .` and `uv run --locked ruff format --check .`.
- `uv run --locked mypy` for strict runtime typing.
- `uv run --locked pylint custom_components/swidgetoutlets`.
- `uv run --locked pytest` for tests and coverage.
- `uv run --locked python scripts/check_coverage.py` and `scripts/check_package.py` for coverage/package gates.

CI also runs hassfest and Marketplace metadata validation. Install local hooks with `uv run --locked pre-commit install`.

## Code and Tests

Use four-space indentation, typed Python, `snake_case` functions, and `PascalCase` classes. Ruff controls formatting and imports. Follow Google-style docstrings. Keep entity properties free of I/O and snapshots immutable. Borrow Home Assistant's session; never close a session owned by another component. Bound network waits and cancel/await background work.

Name tests `tests/test_<behavior>.py`. Require 95% line and branch coverage and 100% configuration-flow coverage. Test failure, cancellation, partial updates, zero/unknown values, and privacy. Keep `strings.json` and `translations/en.json` aligned. Do not commit private captures, access keys, network identifiers, or manufacturer example programs.

## Contributions and Releases

Use short imperative commit subjects describing behavior. PRs explain the problem, changed behavior, validation, and hardware affected; include screenshots for UI changes. Cite manufacturer or directly observed evidence for protocol changes. Never describe the project as clean-room or legally cleared. Preserve MIT and provenance notices. Follow `RELEASE_CHECKLIST.md`; publishing and catalog submission require separate authorization.
