"""Tests for the history/orders parser."""

from __future__ import annotations

import json
from decimal import Decimal
from pathlib import Path
from typing import Any

import pytest

from trading212_extractor.model import ParseError
from trading212_extractor.parse.orders import parse_orders

FIXTURES = Path(__file__).parent / "fixtures"


def _load(name: str) -> dict[str, Any]:
    data: dict[str, Any] = json.loads((FIXTURES / name).read_text())
    return data


def test_parse_orders_reads_fill_and_order_nodes() -> None:
    orders = parse_orders(_load("orders_page1.json"))

    assert len(orders) == 3
    buy = orders[0]
    assert buy.order_id == 800001
    assert buy.fill_id == 900001
    assert buy.ticker == "AAPL_US_EQ"
    assert buy.side == "BUY"
    assert buy.is_buy
    assert buy.order_type == "MARKET"
    assert buy.status == "FILLED"
    assert buy.fill_type == "TRADE"
    assert buy.quantity == Decimal("2.0")
    assert buy.fill_price.amount == Decimal("175.25")
    # fill price is in the instrument's currency, not the account currency.
    assert buy.fill_price.currency == "USD"
    assert buy.net_value.amount == Decimal("-274.19")
    assert buy.net_value.currency == "GBP"
    assert buy.fx_rate == Decimal("0.782")


def test_parse_orders_extracts_instrument_and_taxes() -> None:
    buy = parse_orders(_load("orders_page1.json"))[0]

    assert buy.instrument is not None
    assert buy.instrument.isin == "US0378331005"
    assert buy.instrument.currency == "USD"
    assert [t.name for t in buy.taxes] == ["CURRENCY_CONVERSION_FEE"]
    assert buy.fees_total == Decimal("0.42")


def test_parse_orders_distinguishes_trade_from_corporate_action() -> None:
    orders = parse_orders(_load("orders_page1.json"))

    assert orders[1].is_sell
    assert orders[2].fill_type == "STOCK_SPLIT"
    assert not orders[2].is_trade
    assert orders[0].fees_total == Decimal("0.42")


def test_parse_orders_empty_items() -> None:
    assert parse_orders({"items": [], "nextPagePath": None}) == []


def test_parse_orders_missing_items_raises() -> None:
    with pytest.raises(ParseError, match="missing items"):
        parse_orders({"nextPagePath": None})
