# Extraction and Domain Model

## Endpoints and full-history pagination

Each account's full history is pulled from three cursor-paginated endpoints:

- `GET /api/v0/equity/history/orders` — executed trades, one item per fill.
- `GET /api/v0/equity/history/dividends` — paid dividends.
- `GET /api/v0/equity/history/transactions` — cash movements.

Every response is an envelope `{ "items": [...], "nextPagePath": <string|null> }`. Extraction starts
at each endpoint's base path with `limit=50` (the API maximum) and follows `nextPagePath` verbatim
until it is null. A safety valve stops runaway pagination after `MAX_PAGES` pages.

## Rate limiting and backoff

The history endpoints allow 6 requests per minute per account, so the client enforces a minimum
spacing of 10 seconds between requests via an injectable clock/sleeper. A `429` response backs off
using `Retry-After` / `x-ratelimit-reset` (defaulting to a fixed delay) and retries up to a bounded
number of attempts before raising `ApiError`. `Retry-After` accepts a seconds value or an HTTP-date;
an `x-ratelimit-reset` large enough to be an absolute Unix epoch is converted to a delay from now.
`401`/`403` raise `AuthError`; other `>= 400` responses and non-JSON bodies raise `ApiError`.

## Orchestration and deduplication

Each account is extracted independently and its records are labelled with the account name. Orders
deduplicate by `(order_id, fill_id)`, falling back to the record's full content when a fill has no
`fill_id` so distinct fill-less corporate-action fills are not collapsed; dividends and transactions
deduplicate by their `reference`, or by full content when the reference is blank.

## Requests and parsing shape

The orders endpoint returns each item as `{ "fill": {...}, "order": {...} }`: the fill carries the
executed `price`, `quantity`, `filledAt`, fill `type` (`TRADE`, `STOCK_SPLIT`, …), `tradingMethod`,
and a `walletImpact` block (account `currency`, `fxRate`, `netValue`, and a `taxes[]` list whose
`quantity` field is the charged monetary amount); the order carries `id`, `ticker`, `side`
(`BUY`/`SELL`), `type`, `status`, and an embedded `instrument` (`ticker`, `isin`, `name`,
`currency`). The fill price is recorded in the instrument's currency; the net value in the account's
currency.

Dividend items carry `amount` (net, account currency), `grossAmountPerShare` (instrument currency),
`quantity`, `paidOn`, `ticker`, `tickerCurrency`, `type`, `reference`, and an `instrument`.
Transaction items carry `amount` (signed, transaction currency), `currency`, `dateTime`,
`reference`, and a `type` of `DEPOSIT`, `WITHDRAW`, `FEE`, or `TRANSFER`.

`ParseError` normalizes missing `items`, a non-list `items`, a non-string `nextPagePath`, a missing
or invalid currency, unparseable numbers or datetimes, and malformed rows caught by the parser
wrappers.

## Domain records

The frozen, slotted records are `Money`, `Instrument`, `TaxCharge`, `Order`, `Dividend`,
`Transaction`, `TradableInstrument`, and `AccountHistory`. Amounts and quantities use `Decimal`;
currencies are ISO-4217 strings. Datetimes are parsed from ISO-8601 (a trailing `Z` is accepted).

## Evidence

- [Domain models](../../src/trading212_extractor/model.py)
- [HTTP client](../../src/trading212_extractor/api/client.py)
- [Rate limiter](../../src/trading212_extractor/api/ratelimit.py)
- [Extraction pipeline](../../src/trading212_extractor/extract/pipeline.py)
- [Parsers](../../src/trading212_extractor/parse/)
- [Orders-parser tests](../../tests/test_orders_parser.py)
- [Dividends-parser tests](../../tests/test_dividends_parser.py)
- [Transactions-parser tests](../../tests/test_transactions_parser.py)
- [Rate-limiter tests](../../tests/test_ratelimit.py)
- [Client tests](../../tests/test_client.py)
- [Pipeline tests](../../tests/test_pipeline.py)
