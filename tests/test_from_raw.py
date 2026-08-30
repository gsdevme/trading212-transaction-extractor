"""Tests for reconstructing records from the raw CSV (the convert path)."""

from __future__ import annotations

import json
from decimal import Decimal
from pathlib import Path
from typing import Any

import pytest

from trading212_extractor.export import raw_csv
from trading212_extractor.extract.from_raw import histories_from_raw_csv
from trading212_extractor.model import AccountHistory, ParseError
from trading212_extractor.parse.dividends import parse_dividends
from trading212_extractor.parse.orders import parse_orders
from trading212_extractor.parse.transactions import parse_transactions

FIXTURES = Path(__file__).parent / "fixtures"


def _load(name: str) -> dict[str, Any]:
    data: dict[str, Any] = json.loads((FIXTURES / name).read_text())
    return data


def _history(account: str) -> AccountHistory:
    return AccountHistory(
        account=account,
        orders=parse_orders(_load("orders_page1.json")),
        dividends=parse_dividends(_load("dividends_page1.json")),
        transactions=parse_transactions(_load("transactions_page1.json")),
    )


def test_roundtrip_preserves_records_grouped_by_account(tmp_path: Path) -> None:
    path = tmp_path / "raw.csv"
    raw_csv.write_csv(raw_csv.build_rows([_history("ISA"), _history("Invest")]), path)

    histories = histories_from_raw_csv(path)

    assert [h.account for h in histories] == ["ISA", "Invest"]
    isa = histories[0]
    assert len(isa.orders) == 3
    assert len(isa.dividends) == 2
    assert len(isa.transactions) == 6


def test_roundtrip_preserves_order_values(tmp_path: Path) -> None:
    path = tmp_path / "raw.csv"
    raw_csv.write_csv(raw_csv.build_rows([_history("ISA")]), path)

    order = next(o for o in histories_from_raw_csv(path)[0].orders if o.side == "BUY")

    assert order.order_id == 800001
    assert order.quantity == Decimal("2.0")
    assert order.fill_price.amount == Decimal("175.25")
    # The instrument (price) currency survives the round-trip, distinct from GBP.
    assert order.fill_price.currency == "USD"
    assert order.net_value.currency == "GBP"
    assert order.fees_total == Decimal("0.42")  # reconstructed from the fees column
    assert order.instrument is not None
    assert order.instrument.isin == "US0378331005"


def test_unknown_kind_raises(tmp_path: Path) -> None:
    path = tmp_path / "raw.csv"
    header = ",".join(raw_csv.COLUMNS)
    row = ["mystery"] + [""] * (len(raw_csv.COLUMNS) - 1)
    path.write_text(f"{header}\n{','.join(row)}\n", encoding="utf-8")

    with pytest.raises(ParseError, match="unknown row kind"):
        histories_from_raw_csv(path)
