"""Tests for the history/dividends parser."""

from __future__ import annotations

import json
from decimal import Decimal
from pathlib import Path
from typing import Any

import pytest

from trading212_extractor.model import ParseError
from trading212_extractor.parse.dividends import parse_dividends

FIXTURES = Path(__file__).parent / "fixtures"


def _load(name: str) -> dict[str, Any]:
    data: dict[str, Any] = json.loads((FIXTURES / name).read_text())
    return data


def test_parse_dividends_reads_fields() -> None:
    dividends = parse_dividends(_load("dividends_page1.json"))

    assert len(dividends) == 2
    first = dividends[0]
    assert first.reference == "DIV-0001"
    assert first.ticker == "AAPL_US_EQ"
    assert first.dividend_type == "ORDINARY"
    assert first.quantity == Decimal("2.0")
    assert first.amount.amount == Decimal("3.71")  # net, account currency
    assert first.amount.currency == "GBP"
    assert first.gross_amount_per_share == Decimal("0.24")
    assert first.ticker_currency == "USD"
    assert first.instrument is not None
    assert first.instrument.isin == "US0378331005"


def test_parse_dividends_preserves_interest_type() -> None:
    dividends = parse_dividends(_load("dividends_page1.json"))
    assert dividends[1].dividend_type == "INTEREST"


def test_parse_dividends_missing_currency_raises() -> None:
    payload = {"items": [{"amount": 1.0, "ticker": "X", "reference": "R"}], "nextPagePath": None}
    with pytest.raises(ParseError, match="currency"):
        parse_dividends(payload)
