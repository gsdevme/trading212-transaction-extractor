# Repository Guidelines

## Project Structure & Module Organization

Application code lives in `src/trading212_extractor/`. Packages are organized by responsibility:
`api/` handles the rate-limited raw-key HTTP client, `extract/` coordinates cursor pagination and
per-account orchestration, `parse/` converts API payloads into domain records, and `export/`
produces raw and Wealthfolio CSVs. Shared models, symbology, and configuration belong in `model.py`,
`symbology.py`, and `config.py`; secret resolution in `secrets_op.py`; CLI wiring in `cli.py`.

Tests live in `tests/` and generally mirror the source modules. Redacted JSON samples belong in
`tests/fixtures/`. Design notes are under `docs/`; the root `ticker-symbol-map.json` contains the
editable Trading212-to-Yahoo ticker mapping.

## Build, Test, and Development Commands

- `uv sync` installs the locked runtime and development dependencies.
- `uv run pytest` runs the full test suite without network access.
- `uv run ruff check .` checks lint rules and import ordering.
- `uv run ruff format --check .` verifies formatting without rewriting files.
- `uv run mypy src tests` runs strict static type checking.
- `uv build` creates source and wheel distributions.
- `uv run trading212-extract convert --input tests/fixtures/sample_raw.csv` rebuilds Wealthfolio
  files from an existing raw export (offline).

## Coding Style & Naming Conventions

Target Python 3.13, use four-space indentation, and keep lines within 100 characters. Add precise
type annotations; mypy strict mode applies to source and tests. Prefer `pathlib.Path`, immutable
dataclasses for records, and `Decimal` for money. Use `snake_case` for modules, functions, and
variables; `CapWords` for classes; and descriptive constants in `UPPER_SNAKE_CASE`.

## Testing Guidelines

Use pytest. Name files `test_<module>.py` and tests `test_<behavior>`. Add a regression test before
fixing a bug, and cover mapped/unmapped, missing, malformed, and boundary cases relevant to a
change. Keep tests offline: the `op` runner, the HTTP transport, and the pipeline's `HistoryApi` are
injectable seams.

## Commit & Pull Request Guidelines

Follow the repository's Conventional Commit pattern: `feat(export): ...`, `fix(extract): ...`,
and `docs: ...`. Keep commits atomic and imperative. Pull requests should explain the user impact,
summarize implementation choices, and list verification commands and results. Call out changes to
CSV formats, mappings, authentication, or API handling.

## Security & Configuration Tips

Never commit `.env` or `out/`; they may contain secret references or financial data. Store only
`op://` references in environment configuration, use redacted fixtures, and review generated CSVs
before sharing them. API keys are for personal use against your own accounts only.

## Trading212 API expertise

For Trading212 API questions (endpoints, auth, pagination, rate limits, response schemas, symbology,
classification), consult the `trading212-expert` agent (`.claude/agents/trading212-expert.md`, also
exposed at `.agents/skills/trading212-expert/SKILL.md`).

## Spec-Driven Development

`docs/specs/` is the normative description of currently supported behavior and architecture. Before
changing or auditing behavior, data contracts, security boundaries, CLI interfaces, or documented
architecture, use `.agents/skills/maintaining-project-specs/SKILL.md`. Propose and obtain approval
for spec changes before implementation. Reconcile relevant specs, tests, and source before
considering an approved behavior change complete.

Drift audits are read-only by default: report evidence and resolution options, then obtain approval
before changing specs, tests, or implementation.
