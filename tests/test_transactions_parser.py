"""Tests for the history/transactions parser."""

from __future__ import annotations

import json
from decimal import Decimal
from pathlib import Path
from typing import Any

from trading212_extractor.parse.transactions import parse_transactions

FIXTURES = Path(__file__).parent / "fixtures"


def _load(name: str) -> dict[str, Any]:
    data: dict[str, Any] = json.loads((FIXTURES / name).read_text())
    return data


def test_parse_transactions_reads_typed_movements() -> None:
    transactions = parse_transactions(_load("transactions_page1.json"))

    assert [t.type for t in transactions] == [
        "DEPOSIT",
        "WITHDRAW",
        "FEE",
        "TRANSFER",
        "TRANSFER",
        "CARD_CASHBACK",
    ]
    deposit = transactions[0]
    assert deposit.reference == "TXN-0001"
    assert deposit.amount.amount == Decimal("1000.0")
    assert deposit.amount.currency == "GBP"
    assert transactions[1].amount.amount == Decimal("-250.0")  # signed
