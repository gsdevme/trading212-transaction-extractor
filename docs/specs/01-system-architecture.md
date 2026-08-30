# System Architecture

## Purpose and scope

Trading212 Transaction Extractor is a personal tool that pulls the full transaction history for one
or more Trading212 accounts through the public REST API and emits a canonical raw CSV plus
per-account [Wealthfolio](https://wealthfolio.app) import CSVs. It covers executed trades,
dividends, and cash movements (deposits, withdrawals, fees, transfers), and normalises Trading212
ticker symbology to Wealthfolio/Yahoo symbols.

Each Trading212 API key authenticates exactly one account, so accounts are configured and extracted
independently and every output record is labelled with its account name.

## Runtime flows

The `run` flow is:

```text
run -> per account: raw-key HTTP client -> paginate orders + dividends + transactions (cursor)
    -> parse -> dedupe -> raw CSV -> per-account Wealthfolio CSVs
```

The network-free conversion flow is:

```text
convert -> raw CSV -> per-account Wealthfolio CSVs
```

## Package boundaries and dependencies

- `api/` owns the rate-limited HTTP client and the request-spacing limiter.
- `extract/` owns cursor pagination, per-account orchestration, dedup, and reconstruction from the
  raw CSV.
- `parse/` owns pure conversion of API JSON payloads into domain records.
- `export/` owns the raw and Wealthfolio output contracts.
- [`model.py`](../../src/trading212_extractor/model.py) owns immutable records.
- [`symbology.py`](../../src/trading212_extractor/symbology.py) owns ticker normalisation.
- [`config.py`](../../src/trading212_extractor/config.py) owns account discovery and runtime paths.
- [`secrets_op.py`](../../src/trading212_extractor/secrets_op.py) owns 1Password key resolution.
- [`cli.py`](../../src/trading212_extractor/cli.py) wires the layers together.

The CLI composes lower layers. Exporters and parsers depend on the domain models. Pure parsing and
export code does not perform network I/O and does not depend on `httpx`.

## Current limitations

- Live-equity history only: `orders`, `dividends`, and `transactions`. CFD accounts and pies are
  out of scope.
- The transactions endpoint's `type` enum exposes no interest-on-cash movement, so interest earned
  on uninvested cash is not currently exported.
- The dividends endpoint reports a net amount with no withholding-tax breakdown, so no separate
  `TAX` row is derived from a dividend.
- The tool relies on the documented Trading212 endpoints and schemas, which can change.

## Evidence

- [CLI](../../src/trading212_extractor/cli.py)
- [API package](../../src/trading212_extractor/api/)
- [Extraction package](../../src/trading212_extractor/extract/)
- [Parsing package](../../src/trading212_extractor/parse/)
- [Export package](../../src/trading212_extractor/export/)
- [Domain models](../../src/trading212_extractor/model.py)
- [Pipeline tests](../../tests/test_pipeline.py)
- [Raw-conversion tests](../../tests/test_from_raw.py)
