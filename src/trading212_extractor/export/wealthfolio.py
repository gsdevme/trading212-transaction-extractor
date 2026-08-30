"""Map parsed records to Wealthfolio activity-import rows.

Wealthfolio import columns (see https://wealthfolio.app/docs/guide/csv-import/):
    date, symbol, instrumentType, quantity, activityType, unitPrice, currency,
    fee, amount, fxRate, subtype, isin, account, comment

Classification (structured by the API's own enums, not narrative parsing):

- history/orders: ``TRADE`` fills -> BUY or SELL (by ``side``). Non-trade fills
  (STOCK_SPLIT, FOP, ...) are reported and omitted.
- history/dividends: -> DIVIDEND for the net ``amount``. The API exposes no
  withholding-tax figure, so no separate TAX row is emitted.
- history/transactions: DEPOSIT -> DEPOSIT, WITHDRAW -> WITHDRAWAL,
  FEE -> FEE, TRANSFER -> TRANSFER_IN / TRANSFER_OUT by amount sign.
- Unknown enum values are reported (warned) and omitted.

Forward-compatible hooks: INTEREST and TAX are recognised activity types with a
defined sort position even though the current API exposes no source for them
(interest-on-cash is not on the transactions endpoint; dividend withholding is
not itemised). They will map cleanly if Trading212 adds those fields.
"""

from __future__ import annotations

import csv
import logging
import re
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

from trading212_extractor.model import AccountHistory, Dividend, Order, Transaction
from trading212_extractor.symbology import to_yahoo_symbol

logger = logging.getLogger("trading212_extractor.wealthfolio")

COLUMNS = [
    "date",
    "symbol",
    "instrumentType",
    "quantity",
    "activityType",
    "unitPrice",
    "currency",
    "fee",
    "amount",
    "fxRate",
    "subtype",
    "isin",
    "account",
    "comment",
]

# Trades that map to Wealthfolio BUY/SELL; other fill types are corporate actions.
TRADE_FILL_TYPE = "TRADE"

# Transaction ``type`` enum -> Wealthfolio activityType (TRANSFER resolved by sign).
_TRANSACTION_ACTIVITY = {
    "DEPOSIT": "DEPOSIT",
    "WITHDRAW": "WITHDRAWAL",
    "FEE": "FEE",
}

# Cash-safe write order: credits before debits so a running balance never dips
# negative on import. INTEREST/TAX are reserved for forward compatibility.
_ACTIVITY_TYPE_SORT_ORDER = {
    "TRANSFER_IN": 0,
    "DEPOSIT": 1,
    "DIVIDEND": 2,
    "INTEREST": 3,
    "SELL": 4,
    "FEE": 5,
    "TAX": 6,
    "WITHDRAWAL": 7,
    "TRANSFER_OUT": 8,
    "BUY": 9,
}


@dataclass(frozen=True, slots=True)
class WealthfolioExport:
    rows: list[dict[str, str]]
    unmapped: list[str] = field(default_factory=list)


def _date(value: datetime | None) -> str:
    return value.date().isoformat() if value else ""


def _order_row(order: Order, symbols: Mapping[str, str]) -> dict[str, str]:
    isin = order.instrument.isin if order.instrument else None
    return {
        "date": _date(order.filled_at),
        "symbol": to_yahoo_symbol(order.ticker, symbols),
        "instrumentType": "EQUITY",
        "quantity": str(order.quantity),
        "activityType": "BUY" if order.is_buy else "SELL",
        "unitPrice": str(order.fill_price.amount),
        "currency": order.fill_price.currency,
        "fee": str(order.fees_total),
        "amount": str(abs(order.quantity * order.fill_price.amount)),
        "fxRate": str(order.fx_rate) if order.fx_rate is not None else "",
        "subtype": "",
        "isin": isin or "",
        "account": "",  # filled in by build_rows
        "comment": order.order_type,
    }


def _dividend_row(dividend: Dividend, symbols: Mapping[str, str]) -> dict[str, str]:
    isin = dividend.instrument.isin if dividend.instrument else None
    return {
        "date": _date(dividend.paid_on),
        "symbol": to_yahoo_symbol(dividend.ticker, symbols),
        "instrumentType": "EQUITY",
        "quantity": str(dividend.quantity),
        "activityType": "DIVIDEND",
        "unitPrice": "",
        "currency": dividend.amount.currency,
        "fee": "0",
        "amount": str(abs(dividend.amount.amount)),
        "fxRate": "",
        "subtype": dividend.dividend_type,
        "isin": isin or "",
        "account": "",
        "comment": dividend.reference,
    }


def _transaction_activity(transaction: Transaction) -> str | None:
    mapped = _TRANSACTION_ACTIVITY.get(transaction.type)
    if mapped is not None:
        return mapped
    if transaction.type == "TRANSFER":
        return "TRANSFER_IN" if transaction.amount.amount >= 0 else "TRANSFER_OUT"
    return None


def _transaction_row(transaction: Transaction, activity: str) -> dict[str, str]:
    return {
        "date": _date(transaction.date_time),
        "symbol": f"$CASH-{transaction.amount.currency}",
        "instrumentType": "",
        "quantity": "1",
        "activityType": activity,
        "unitPrice": "1",
        "currency": transaction.amount.currency,
        "fee": "0",
        "amount": str(abs(transaction.amount.amount)),
        "fxRate": "",
        "subtype": "",
        "isin": "",
        "account": "",
        "comment": transaction.reference,
    }


def build_rows(
    histories: Iterable[AccountHistory],
    *,
    ticker_symbol_map: Mapping[str, str] | None = None,
) -> WealthfolioExport:
    """Build Wealthfolio rows from parsed per-account histories."""
    symbols = ticker_symbol_map or {}
    rows: list[dict[str, str]] = []
    unmapped: list[str] = []

    for history in histories:
        account = history.account
        for order in history.orders:
            if order.fill_type != TRADE_FILL_TYPE:
                unmapped.append(f"order fill type {order.fill_type!r} (ticker {order.ticker})")
                continue
            row = _order_row(order, symbols)
            row["account"] = account
            rows.append(row)

        for dividend in history.dividends:
            row = _dividend_row(dividend, symbols)
            row["account"] = account
            rows.append(row)

        for transaction in history.transactions:
            activity = _transaction_activity(transaction)
            if activity is None:
                unmapped.append(f"transaction type {transaction.type!r}")
                continue
            row = _transaction_row(transaction, activity)
            row["account"] = account
            rows.append(row)

    for note in dict.fromkeys(unmapped):  # unique, order-preserving
        logger.warning("unmapped record (left out of Wealthfolio): %s", note)

    return WealthfolioExport(rows=rows, unmapped=unmapped)


def write_csv(rows: list[dict[str, str]], path: Path) -> None:
    """Write Wealthfolio rows to ``path`` in cash-safe chronological order."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=COLUMNS)
        writer.writeheader()
        writer.writerows(
            sorted(
                rows,
                key=lambda row: (
                    row["date"],
                    _ACTIVITY_TYPE_SORT_ORDER.get(
                        row["activityType"], len(_ACTIVITY_TYPE_SORT_ORDER)
                    ),
                ),
            )
        )


def account_slug(name: str) -> str:
    """Filesystem-safe slug for an account name (for per-account filenames)."""
    slug = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")
    return slug or "account"


def write_csv_per_account(
    rows: list[dict[str, str]], out_dir: Path, *, prefix: str = "wealthfolio"
) -> list[Path]:
    """Write one Wealthfolio CSV per account; returns the paths written."""
    by_account: dict[str, list[dict[str, str]]] = {}
    for row in rows:
        by_account.setdefault(row["account"], []).append(row)

    out_dir.mkdir(parents=True, exist_ok=True)
    paths: list[Path] = []
    for account, account_rows in by_account.items():
        path = out_dir / f"{prefix}_{account_slug(account)}.csv"
        write_csv(account_rows, path)
        paths.append(path)
    return paths
