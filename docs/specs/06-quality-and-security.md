# Quality and Security

## Engineering standards

The project requires Python 3.13 or later and uses uv, strict mypy, pytest, and Ruff linting and
formatting. Keep lines to 100 characters; prefer `pathlib.Path`, immutable dataclasses, and
`Decimal` for money. Tests mirror their responsibilities and use redacted JSON fixtures without
network access: the `op` runner, the HTTP transport, and the pipeline's `HistoryApi` are all
injectable seams.

Behavior changes and bug fixes require relevant failure-mode tests. Source and tests must pass the
project's pytest, Ruff, and mypy checks.

## Verification commands

The supported commands are:

```bash
uv sync
uv run pytest
uv run ruff check .
uv run ruff format --check .
uv run mypy src tests
uv build
uv run trading212-extract convert --input tests/fixtures/sample_raw.csv
```

A live smoke test requires a real `op` session and API key:
`uv run trading212-extract run --env live`.

## Security and usage

Never commit or share real contents from `.env` or `out/`; they hold secret references and financial
data. Environment configuration contains only `op://` secret references; fixtures must remain
redacted; and generated CSVs require review before sharing. API keys are redacted from `repr` and
never persisted. The tool is for personal use against the user's own accounts only.

Use Conventional Commit messages such as `feat(export): add symbol mapping`,
`fix(extract): follow cursor pagination`, and `docs: define current project specifications`.

## Evidence

- [Project configuration](../../pyproject.toml)
- [Git ignore rules](../../.gitignore)
- [Repository guidelines](../../AGENTS.md)
- [Environment template](../../.env.example)
- [Representative parser tests](../../tests/test_orders_parser.py)
- [Representative export tests](../../tests/test_wealthfolio_export.py)
