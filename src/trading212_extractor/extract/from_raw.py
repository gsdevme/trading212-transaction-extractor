"""Reconstruct typed records, grouped by account, from the lossless raw CSV.

Lets the Wealthfolio CSVs be rebuilt from ``trading212_transactions.csv`` without
hitting the API (the ``convert`` command).
"""

from __future__ import annotations

import csv
from datetime import datetime
from decimal import Decimal
from pathlib import Path
from typing import Any

from trading212_extractor.model import (
    AccountHistory,
    Dividend,
    Instrument,
    Money,
    Order,
    ParseError,
    TaxCharge,
    Transaction,
)


def histories_from_raw_csv(path: Path) -> list[AccountHistory]:
    """Read a raw transactions CSV back into per-account histories."""
    orders: dict[str, list[Order]] = {}
    dividends: dict[str, list[Dividend]] = {}
    transactions: dict[str, list[Transaction]] = {}
    order_accounts: list[str] = []  # preserves first-seen account order

    with path.open(newline="", encoding="utf-8") as fh:
        for row in csv.DictReader(fh):
            account = row.get("account", "")
            if account not in orders:
                orders[account] = []
                dividends[account] = []
                transactions[account] = []
                order_accounts.append(account)

            kind = row.get("kind")
            if kind not in ("order", "dividend", "transaction"):
                raise ParseError(f"unknown row kind: {kind!r}")
            try:
                if kind == "order":
                    orders[account].append(_order(row))
                elif kind == "dividend":
                    dividends[account].append(_dividend(row))
                else:
                    transactions[account].append(_transaction(row))
            except (KeyError, ValueError, ArithmeticError) as exc:
                raise ParseError(f"malformed {kind} row: {exc}") from exc

    return [
        AccountHistory(
            account=account,
            orders=orders[account],
            dividends=dividends[account],
            transactions=transactions[account],
        )
        for account in order_accounts
    ]


def _dt(value: str) -> datetime | None:
    return datetime.fromisoformat(value) if value else None


def _instrument(row: dict[str, Any]) -> Instrument | None:
    ticker = row.get("ticker") or ""
    if not ticker:
        return None
    return Instrument(
        ticker=ticker,
        isin=row.get("isin") or None,
        name=row.get("name") or None,
        currency=row.get("ticker_currency") or None,
    )


def _order(row: dict[str, Any]) -> Order:
    currency = row["currency"]
    price_currency = row.get("price_currency") or currency
    fees = Decimal(row.get("fees") or "0")
    # Reconstruct a single tax line so the Wealthfolio ``fee`` column round-trips;
    # the individual per-tax breakdown is not retained by the raw CSV.
    taxes = (
        [TaxCharge(name="RECONSTRUCTED", amount=fees, currency=currency, charged_at=None)]
        if fees
        else []
    )
    return Order(
        order_id=int(row["order_id"]),
        fill_id=int(row["fill_id"]) if row.get("fill_id") else None,
        ticker=row["ticker"],
        side=row["side"],
        order_type=row["order_type"],
        status=row["status"],
        fill_type=row["fill_type"],
        trading_method=row["trading_method"],
        quantity=Decimal(row["quantity"]),
        fill_price=Money(amount=Decimal(row["unit_price"]), currency=price_currency),
        net_value=Money(amount=Decimal(row["net_value"]), currency=currency),
        fx_rate=Decimal(row["fx_rate"]) if row.get("fx_rate") else None,
        filled_at=_dt(row["date"]),
        created_at=None,
        instrument=_instrument(row),
        taxes=taxes,
    )


def _dividend(row: dict[str, Any]) -> Dividend:
    return Dividend(
        reference=row["reference"],
        ticker=row["ticker"],
        dividend_type=row["dividend_type"],
        quantity=Decimal(row["quantity"]),
        amount=Money(amount=Decimal(row["net_value"]), currency=row["currency"]),
        gross_amount_per_share=Decimal(row["gross_amount_per_share"] or "0"),
        ticker_currency=row.get("ticker_currency") or None,
        paid_on=_dt(row["date"]),
        instrument=_instrument(row),
    )


def _transaction(row: dict[str, Any]) -> Transaction:
    return Transaction(
        reference=row["reference"],
        type=row["transaction_type"],
        amount=Money(amount=Decimal(row["net_value"]), currency=row["currency"]),
        date_time=_dt(row["date"]),
    )
