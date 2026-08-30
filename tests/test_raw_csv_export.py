"""Tests for the lossless raw CSV exporter."""

from __future__ import annotations

import csv
import json
from pathlib import Path
from typing import Any

from trading212_extractor.export import raw_csv
from trading212_extractor.model import AccountHistory
from trading212_extractor.parse.dividends import parse_dividends
from trading212_extractor.parse.orders import parse_orders
from trading212_extractor.parse.transactions import parse_transactions

FIXTURES = Path(__file__).parent / "fixtures"


def _load(name: str) -> dict[str, Any]:
    data: dict[str, Any] = json.loads((FIXTURES / name).read_text())
    return data


def _history() -> AccountHistory:
    return AccountHistory(
        account="ISA",
        orders=parse_orders(_load("orders_page1.json")),
        dividends=parse_dividends(_load("dividends_page1.json")),
        transactions=parse_transactions(_load("transactions_page1.json")),
    )


def test_build_rows_emits_every_record_with_kind() -> None:
    rows = raw_csv.build_rows([_history()])

    kinds = [r["kind"] for r in rows]
    assert kinds.count("order") == 3
    assert kinds.count("dividend") == 2
    assert kinds.count("transaction") == 6


def test_order_row_is_lossless() -> None:
    rows = raw_csv.build_rows([_history()])
    order = next(r for r in rows if r["kind"] == "order" and r["side"] == "BUY")

    assert order["account"] == "ISA"
    assert order["ticker"] == "AAPL_US_EQ"
    assert order["isin"] == "US0378331005"
    assert order["quantity"] == "2.0"
    assert order["unit_price"] == "175.25"
    assert order["currency"] == "GBP"  # account currency (net value)
    assert order["price_currency"] == "USD"  # instrument currency (unit price)
    assert order["net_value"] == "-274.19"
    assert order["fx_rate"] == "0.782"
    assert order["fees"] == "0.42"
    assert order["order_id"] == "800001"
    assert order["fill_id"] == "900001"
    assert order["fill_type"] == "TRADE"


def test_dividend_row_keeps_gross_per_share() -> None:
    rows = raw_csv.build_rows([_history()])
    dividend = next(r for r in rows if r["kind"] == "dividend" and r["reference"] == "DIV-0001")

    assert dividend["net_value"] == "3.71"
    assert dividend["gross_amount_per_share"] == "0.24"
    assert dividend["dividend_type"] == "ORDINARY"
    assert dividend["ticker_currency"] == "USD"


def test_transaction_row_signed_amount() -> None:
    rows = raw_csv.build_rows([_history()])
    withdraw = next(r for r in rows if r["transaction_type"] == "WITHDRAW")

    assert withdraw["net_value"] == "-250.0"
    assert withdraw["currency"] == "GBP"


def test_write_csv_header_matches_columns(tmp_path: Path) -> None:
    out = tmp_path / "raw.csv"
    raw_csv.write_csv(raw_csv.build_rows([_history()]), out)

    with out.open() as fh:
        reader = csv.DictReader(fh)
        assert reader.fieldnames == raw_csv.COLUMNS
