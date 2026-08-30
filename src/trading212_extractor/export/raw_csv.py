"""Lossless CSV of everything parsed: one row per order, dividend, or transaction.

A single file with a ``kind`` discriminator and the union of the three record
shapes (blank where not applicable), so nothing extracted is thrown away and the
Wealthfolio export can be rebuilt offline via ``convert``.
"""

from __future__ import annotations

import csv
from collections.abc import Iterable
from datetime import datetime
from pathlib import Path

from trading212_extractor.model import (
    AccountHistory,
    Dividend,
    Instrument,
    Order,
    Transaction,
)

COLUMNS = [
    "kind",
    "account",
    "date",
    "reference",
    "ticker",
    "isin",
    "name",
    "currency",
    "price_currency",
    "side",
    "order_type",
    "status",
    "fill_type",
    "trading_method",
    "quantity",
    "unit_price",
    "net_value",
    "fx_rate",
    "fees",
    "gross_amount_per_share",
    "dividend_type",
    "ticker_currency",
    "transaction_type",
    "order_id",
    "fill_id",
]


def _iso(value: datetime | None) -> str:
    return value.isoformat() if value else ""


def _instrument_fields(instrument: Instrument | None) -> tuple[str, str]:
    if instrument is None:
        return "", ""
    return instrument.isin or "", instrument.name or ""


def _blank_row() -> dict[str, str]:
    return dict.fromkeys(COLUMNS, "")


def _order_row(account: str, order: Order) -> dict[str, str]:
    isin, name = _instrument_fields(order.instrument)
    row = _blank_row()
    row.update(
        {
            "kind": "order",
            "account": account,
            "date": _iso(order.filled_at),
            "ticker": order.ticker,
            "isin": isin,
            "name": name,
            "currency": order.net_value.currency,
            "price_currency": order.fill_price.currency,
            "side": order.side,
            "order_type": order.order_type,
            "status": order.status,
            "fill_type": order.fill_type,
            "trading_method": order.trading_method,
            "quantity": str(order.quantity),
            "unit_price": str(order.fill_price.amount),
            "net_value": str(order.net_value.amount),
            "fx_rate": str(order.fx_rate) if order.fx_rate is not None else "",
            "fees": str(order.fees_total),
            "order_id": str(order.order_id),
            "fill_id": str(order.fill_id) if order.fill_id is not None else "",
        }
    )
    return row


def _dividend_row(account: str, dividend: Dividend) -> dict[str, str]:
    isin, name = _instrument_fields(dividend.instrument)
    row = _blank_row()
    row.update(
        {
            "kind": "dividend",
            "account": account,
            "date": _iso(dividend.paid_on),
            "reference": dividend.reference,
            "ticker": dividend.ticker,
            "isin": isin,
            "name": name,
            "currency": dividend.amount.currency,
            "quantity": str(dividend.quantity),
            "net_value": str(dividend.amount.amount),
            "gross_amount_per_share": str(dividend.gross_amount_per_share),
            "dividend_type": dividend.dividend_type,
            "ticker_currency": dividend.ticker_currency or "",
        }
    )
    return row


def _transaction_row(account: str, transaction: Transaction) -> dict[str, str]:
    row = _blank_row()
    row.update(
        {
            "kind": "transaction",
            "account": account,
            "date": _iso(transaction.date_time),
            "reference": transaction.reference,
            "currency": transaction.amount.currency,
            "net_value": str(transaction.amount.amount),
            "transaction_type": transaction.type,
        }
    )
    return row


def build_rows(histories: Iterable[AccountHistory]) -> list[dict[str, str]]:
    """Build the lossless rows (orders, then dividends, then transactions)."""
    rows: list[dict[str, str]] = []
    for history in histories:
        rows.extend(_order_row(history.account, o) for o in history.orders)
        rows.extend(_dividend_row(history.account, d) for d in history.dividends)
        rows.extend(_transaction_row(history.account, t) for t in history.transactions)
    return rows


def write_csv(rows: list[dict[str, str]], path: Path) -> None:
    """Write the lossless CSV to ``path``."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=COLUMNS)
        writer.writeheader()
        writer.writerows(rows)
