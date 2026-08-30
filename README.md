# trading212-transaction-extractor

Extract the full transaction history for one or more **Trading212** accounts via the public REST API
and write a lossless raw CSV plus per-account [Wealthfolio](https://wealthfolio.app) import CSVs.

`run` resolves each account's API key from **1Password (`op`)**, then paginates the Trading212
history endpoints (orders, dividends, transactions) for **all configured accounts** and their
**full history**. It parses those responses into typed records and writes:

- `out/trading212_transactions.csv` — canonical lossless raw export.
- `out/wealthfolio_<account>.csv` — per-account Wealthfolio imports.

Trading212 issues **one API key per account**, so accounts are configured by adding a line to `.env`.

> Personal use only, against your own accounts.

## Usage

```bash
uv sync

# Configure 1Password secret references (op:// notation), one key per account:
cp .env.example .env                  # then edit TRADING212_OP_API_KEY_<ACCOUNT> refs

# Extract the full history for every configured account:
uv run trading212-extract run

# Target the demo environment instead of live:
uv run trading212-extract run --env demo

# Rebuild the Wealthfolio CSVs from an existing raw export (no network):
uv run trading212-extract convert
```

`run` reads each `TRADING212_OP_API_KEY_<ACCOUNT>` reference, resolves it with `op read` (which may
prompt for authorization), and sends the key in the `Authorization` header. It respects the API's
6-requests-per-minute limit and follows cursor pagination to the end of history, then writes the
canonical raw export plus one `out/wealthfolio_<account>.csv` per account.

`convert` reads an existing `out/trading212_transactions.csv` (or `--input PATH`) and re-emits the
per-account Wealthfolio CSVs — handy for tweaking the mapping without re-fetching.

Wealthfolio symbols can be corrected in the root-level `ticker-symbol-map.json`, which maps
Trading212 tickers to Yahoo Finance symbols:

```json
{
  "VUAG_EQ": "VUAG.L",
  "AAPL_US_EQ": "AAPL"
}
```

Both `run` and `convert` apply this mapping. Tickers without an entry fall back to the bare base
symbol (everything before the first `_`), and the raw CSV always retains Trading212's original ticker
and the ISIN.

> `out/` and `.env` are gitignored — they hold real account data and secret references.

## Development

Requires [uv](https://docs.astral.sh/uv/).

```bash
uv sync                      # create env + install deps
uv run pytest                # tests (offline: fixtures, fake op/HTTP seams)
uv run ruff check            # lint
uv run ruff format --check   # format check
uv run mypy src tests        # types
```

## Design

The current project specifications live in [`docs/specs/`](docs/specs/README.md). They describe the
supported architecture and behavior and are reconciled against source and tests as the project
changes. Earlier design notes under `docs/superpowers/` are retained as historical context.
