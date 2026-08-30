# CSV Exports

## Canonical raw CSV

The raw CSV uses this exact 25-column order from `raw_csv.COLUMNS`:

```text
kind, account, date, reference, ticker, isin, name, currency, price_currency, side, order_type,
status, fill_type, trading_method, quantity, unit_price, net_value, fx_rate, fees,
gross_amount_per_share, dividend_type, ticker_currency, transaction_type, order_id, fill_id
```

`kind` distinguishes `order`, `dividend`, and `transaction`; fields not applicable to a kind are
blank. `currency` is the account currency (net value); `price_currency` is the instrument currency
(unit price), so a multi-currency order round-trips losslessly. Cash and dividend amounts remain
signed in `net_value`. `fees` is the summed tax/fee total for an order.

`convert` reconstructs typed records grouped by account from the canonical raw CSV, rebuilds the
Wealthfolio exports without network access, and rejects unknown `kind` values. The per-tax breakdown
is not retained by the raw CSV: a single reconstructed tax line preserves the Wealthfolio `fee`
column.

## Wealthfolio CSV

The Wealthfolio CSV uses this exact 14-column order from `wealthfolio.COLUMNS`:

```text
date, symbol, instrumentType, quantity, activityType, unitPrice, currency, fee, amount, fxRate,
subtype, isin, account, comment
```

Order rows use the executed fill quantity and price, `EQUITY` instrument type, the summed `fee`
(expressed in the row's instrument currency — account-currency taxes are converted via the fill's
fxRate; a fee in another currency, or one needing conversion without an fxRate, is omitted and
reported), an `amount` of `abs(quantity * unitPrice)`, the `fxRate` from the fill, and the order type
as comment.
Dividend rows use the net amount with the dividend type as subtype. Cash rows use `$CASH-<currency>`
with quantity and unit price `1`, the absolute amount, and the reference as comment. `symbol` comes
from the symbology rules below; ISIN is always kept in its own column.

## Classification

Records are classified by the API's own enums, not by parsing free text.

| Source / `type` | Wealthfolio activityType |
| --- | --- |
| orders — `TRADE` fill, `side` BUY | `BUY` |
| orders — `TRADE` fill, `side` SELL | `SELL` |
| orders — non-`TRADE` fill (STOCK_SPLIT, FOP, …) | reported (warned) + omitted |
| dividends | `DIVIDEND` (net amount; no withholding split) |
| transactions `DEPOSIT` | `DEPOSIT` |
| transactions `WITHDRAW` | `WITHDRAWAL` |
| transactions `FEE` | `FEE` |
| transactions `TRANSFER` | `TRANSFER_IN` if amount ≥ 0 else `TRANSFER_OUT` |
| unknown `type` | reported (warned) + omitted |

`INTEREST` and `TAX` are recognised Wealthfolio activity types with a defined sort position but have
no source in the current API (interest-on-cash is absent from the transactions enum; dividend
withholding is not itemised). They are retained as forward-compatible hooks.

## Ordering and per-account split

Rows are written per account using safe slugs (`wealthfolio_<slug>.csv`); distinct account names that
slug identically are disambiguated with a numeric suffix (`…-2`) so no file overwrites another. Rows
are sorted by date, then by cash-safe activity order so a running balance never dips negative on
import:

```text
TRANSFER_IN, DEPOSIT, DIVIDEND, INTEREST, SELL, FEE, TAX, WITHDRAWAL, TRANSFER_OUT, BUY
```

## Symbology

`symbol` resolves a Trading212 ticker via the editable root `ticker-symbol-map.json`
(Trading212 ticker → Yahoo symbol) when present, otherwise a suffix-strip fallback that yields the
bare base symbol (`AAPL_US_EQ` → `AAPL`). The fallback cannot infer a Yahoo exchange suffix, so
non-US listings usually need an explicit map entry. A missing map file is an empty mapping; invalid
content raises `TickerSymbolMapError`, which the CLI reports with exit code `2`. The raw CSV always
retains the original Trading212 ticker and ISIN.

## Evidence

- [Raw CSV exporter](../../src/trading212_extractor/export/raw_csv.py)
- [Wealthfolio exporter](../../src/trading212_extractor/export/wealthfolio.py)
- [Symbology](../../src/trading212_extractor/symbology.py)
- [Raw CSV reconstruction](../../src/trading212_extractor/extract/from_raw.py)
- [Raw CSV tests](../../tests/test_raw_csv_export.py)
- [Wealthfolio tests](../../tests/test_wealthfolio_export.py)
- [Symbology tests](../../tests/test_symbology.py)
- [Raw-conversion tests](../../tests/test_from_raw.py)
- [CLI tests](../../tests/test_cli.py)
