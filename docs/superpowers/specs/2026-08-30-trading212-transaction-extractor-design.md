# Trading212 Transaction Extractor — Design Spec

> **Historical design:** This document records the original design and API reconnaissance. It is not
> normative for current behavior; see [`docs/specs/`](../../specs/README.md).

Status: **draft** (data-model + mapping sections are firm).
Date: 2026-08-30.

## 1. Problem & goal

Trading212 offers no convenient full-history export via its app, but it does publish a documented
REST API. We want a personal tool that pulls the **full transaction history** for **multiple
Trading212 accounts** and produces:

- `out/trading212_transactions.csv` — a lossless raw capture of every field the schema represents.
- `out/wealthfolio_<account>.csv` — per-account [Wealthfolio](https://wealthfolio.app) activity
  imports, with Trading212 tickers normalised to Wealthfolio/Yahoo symbols.

It deliberately **mirrors the sibling Vanguard extractor's architecture** (Python + uv, `src/`
layout, `Decimal` money, immutable dataclasses, raw CSV → Wealthfolio mapping, a symbol map, numbered
`docs/specs/`, fixture-driven TDD). The key difference: Trading212 has a documented REST API, so
there is **no browser** — the Playwright/auth/in-page-fetch layer is replaced by a plain HTTP client
with a rate limiter.

## 2. Constraints & decisions

- Python 3.13+, managed by **uv**; **ruff** (lint+format), **mypy** (strict), **pytest**. `src`
  layout, `httpx` for HTTP.
- **1Password `op`** at runtime for API keys; `.env` holds only `op://` references. Keys live only
  in memory and are redacted from `repr`.
- **Multiple accounts** via env prefix `TRADING212_OP_API_KEY_<ACCOUNT>` — one key per account.
- **Legacy raw-key auth**: `Authorization: <api_key>` (no `Bearer`/`Basic`). The API also supports
  HTTP Basic (key/secret); the raw-key scheme is used to keep one secret per account.
- **Symbology**: `ticker-symbol-map.json` (Trading212 ticker → Yahoo symbol) with a suffix-strip
  fallback; ISIN always kept in its own column.
- **Rate limiting**: 6 req/min per account → 10s minimum spacing, honouring `x-ratelimit-*` and
  `429` backoff.

## 3. Architecture

```text
CLI ─► config (discover accounts from env prefix)
    ─► per account: op read (1Password) ─► ApiKey
        ─► Trading212Client (raw-key header, rate-limited) ─► HistoryApi.get(path)
        ─► paginate orders + dividends + transactions (follow nextPagePath)
        ─► parse (JSON ─► domain records) ─► dedupe ─► AccountHistory
    ─► export ─► out/trading212_transactions.csv        (lossless)
             └─► out/wealthfolio_<account>.csv           (mapped, per account)
```

Pure parsers and exporters do no network I/O and are unit-tested against redacted fixtures. The `op`
runner, the HTTP transport, and the pipeline's `HistoryApi` are injectable seams.

### Modules (`src/trading212_extractor/`)
- `config.py` — env-prefix account discovery, environment selection, run paths.
- `secrets_op.py` — `op` wrapper → `ApiKey` (redacted repr).
- `symbology.py` — ticker → Yahoo symbol + map loader.
- `api/{ratelimit,client}.py` — request spacing + raw-key HTTP client.
- `parse/{common,orders,dividends,transactions,instruments}.py` — pure parsers.
- `extract/{pipeline,from_raw}.py` — cursor pagination + per-account orchestration; raw-CSV rebuild.
- `export/{raw_csv,wealthfolio}.py` — the two writers.
- `model.py` — `Money`, `Instrument`, `TaxCharge`, `Order`, `Dividend`, `Transaction`,
  `TradableInstrument`, `AccountHistory`.
- `cli.py` — argparse + orchestration entry point.

## 4. API reconnaissance (2026-08-30)

From the official OpenAPI description (base `https://live.trading212.com` / `demo.trading212.com`):

- **Auth**: HTTP Basic (`base64(KEY:SECRET)`) **or** the legacy raw `Authorization: <key>` header.
  We use the raw-key header. One key = one account.
- **History endpoints** (cursor-paginated, `limit` max 50, `{items, nextPagePath}`; rate limit
  6 req/min):
  - `GET /api/v0/equity/history/orders` — each item is `{fill, order}`. `fill`: `price`, `quantity`,
    `filledAt`, `type` (TRADE/STOCK_SPLIT/FOP/…), `tradingMethod`, `walletImpact`
    (`currency`, `fxRate`, `netValue`, `realisedProfitLoss`, `taxes[]`). `order`: `id`, `ticker`,
    `side` (BUY/SELL), `type`, `status`, `instrument` (`ticker`, `isin`, `name`, `currency`).
    `taxes[].quantity` is the charged monetary amount; `taxes[].name` is an enum (STAMP_DUTY,
    CURRENCY_CONVERSION_FEE, FINRA_FEE, PTM_LEVY, …).
  - `GET /api/v0/equity/history/dividends` — `amount` (net, account currency),
    `grossAmountPerShare` (instrument currency), `quantity`, `paidOn`, `ticker`, `tickerCurrency`,
    `type` (ORDINARY/INTEREST/…), `reference`, `instrument`. **No withholding-tax field.**
  - `GET /api/v0/equity/history/transactions` — `amount` (signed), `currency`, `dateTime`,
    `reference`, `type` ∈ {DEPOSIT, WITHDRAW, FEE, TRANSFER}. **No INTEREST/DIVIDEND type.**
- `GET /api/v0/equity/metadata/instruments` — bare array of `{ticker, isin, name, shortName,
  currencyCode, type, …}`; the symbology source of truth (rate limit 1 req/50s).

### Divergences from the original plan summary
The plan assumed a flatter orders shape and interest/fees arriving via `transactions`. The current
API nests orders as `{fill, order}`, and its transactions enum omits interest. Decisions taken with
the user: build to the current shape; emit net DIVIDEND with no fabricated TAX split; map TRANSFER by
sign; keep INTEREST/TAX/WITHDRAWAL as forward-compatible classification hooks; document
interest-on-cash and dividend withholding as known API limitations.

## 5. Wealthfolio export mapping

Target columns: `date, symbol, instrumentType, quantity, activityType, unitPrice, currency, fee,
amount, fxRate, subtype, isin, account, comment`. Classification is by enum (see
[`docs/specs/04-csv-exports.md`](../../specs/04-csv-exports.md)):

| Source | activityType |
|---|---|
| orders TRADE fill (BUY/SELL) | `BUY` / `SELL` |
| orders non-TRADE fill | reported + omitted |
| dividends | `DIVIDEND` (net) |
| transactions DEPOSIT / WITHDRAW / FEE | `DEPOSIT` / `WITHDRAWAL` / `FEE` |
| transactions TRANSFER | `TRANSFER_IN` / `TRANSFER_OUT` by sign |
| unknown | reported + omitted |

Cash rows use `$CASH-<currency>`; rows are sorted date-then-cash-safe so import balances never go
negative. Symbols use the map with a suffix-strip fallback; ISIN stays separate.

## 6. Testing strategy

- **Parsers**: table-driven tests against committed redacted JSON fixtures per endpoint.
- **Rate limiter / client**: fake clock/sleeper and `httpx.MockTransport` — no real delays or
  network.
- **Pipeline**: a `FakeApi` serving fixtures, covering aggregation, `nextPagePath` following, and
  dedup.
- **Exporters**: richest coverage on `export/wealthfolio.py` — enum classification (each mapped type
  + unknown), net dividend, symbology (mapped/fallback), `$CASH-<CCY>` rows, per-account split and
  slug edge cases, cash-safe sort, raw-CSV round-trip.
- Test-first: write the failing test from the spec, then implement. Regression test before any
  bugfix.

## 7. Milestones

Each post-M0 milestone is implemented under TDD against committed fixtures.

- [x] M0 specs + agent + scaffold
- [x] M1 parsers
- [x] M2 client / rate-limit
- [x] M3 exporters
- [x] M4 orchestration
- [ ] Live smoke test (real T212 API)

### Post-plan hardening

- [x] Code-review round — fee currency conversion, dedup fallbacks, epoch/HTTP-date backoff,
  `ParseError` handling (commit `72a980c`)
