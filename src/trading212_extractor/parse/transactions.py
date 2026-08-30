"""Parse the history/transactions endpoint into Transaction records.

The ``type`` enum is ``WITHDRAW``, ``DEPOSIT``, ``FEE``, or ``TRANSFER``. The
current API does not expose an interest-on-cash type here.
"""

from __future__ import annotations

from typing import Any

from trading212_extractor.model import ParseError, Transaction
from trading212_extractor.parse.common import money, page_items, parse_datetime


def parse_transactions(payload: dict[str, Any]) -> list[Transaction]:
    """Parse a history/transactions page into a list of Transactions."""
    try:
        return [_parse_transaction(item) for item in page_items(payload)]
    except (KeyError, TypeError) as exc:
        raise ParseError(f"malformed transaction item: {exc}") from exc


def _parse_transaction(item: dict[str, Any]) -> Transaction:
    return Transaction(
        reference=item.get("reference") or "",
        type=item.get("type") or "",
        amount=money(item.get("amount", 0), item.get("currency")),
        date_time=parse_datetime(item.get("dateTime")),
    )
