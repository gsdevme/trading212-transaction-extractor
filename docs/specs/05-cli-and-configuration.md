# CLI and Configuration

## Global options

The CLI provides `--version`, `--env-file` (default `.env`), and `--env {live,demo}` (overrides
`TRADING212_ENV`).

## Commands and exit status

- `run` discovers accounts, resolves each key from 1Password, pulls every account's full history,
  writes the raw export, and writes per-account Wealthfolio exports. Configuration errors return
  `2`; mapping errors return `2`; a malformed API payload (`ParseError`) returns `2`; authentication
  or API errors (`AuthError`, `ApiError`, `OpError`) return `3`; success returns `0`.
- `convert` needs neither network nor credentials. It defaults to `out/trading212_transactions.csv`,
  accepts `--input PATH`, and rebuilds the per-account Wealthfolio exports from the raw CSV. A
  missing input, mapping error, or malformed raw CSV (`ParseError`) returns `2`; success returns `0`.

## Runtime configuration

The default `out/` directory is rooted at the repository. The `ticker-symbol-map.json` path is
relative to the working directory. Accounts are discovered from `TRADING212_OP_API_KEY_<ACCOUNT>`
environment variables, each holding an `op://` reference. `TRADING212_ENV` selects the API
environment.

Logging uses INFO level. It reports output paths, per-account record counts, and unmapped records
without exposing keys.

## Evidence

- [CLI](../../src/trading212_extractor/cli.py)
- [Configuration](../../src/trading212_extractor/config.py)
- [Environment template](../../.env.example)
- [CLI tests](../../tests/test_cli.py)
- [Configuration tests](../../tests/test_config.py)
