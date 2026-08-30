"""Parse the history/dividends endpoint into Dividend records."""

from __future__ import annotations

from typing import Any

from trading212_extractor.model import Dividend, ParseError
from trading212_extractor.parse.common import (
    money,
    page_items,
    parse_datetime,
    parse_instrument,
    to_decimal,
)


def parse_dividends(payload: dict[str, Any]) -> list[Dividend]:
    """Parse a history/dividends page into a list of Dividends."""
    try:
        return [_parse_dividend(item) for item in page_items(payload)]
    except (KeyError, TypeError) as exc:
        raise ParseError(f"malformed dividend item: {exc}") from exc


def _parse_dividend(item: dict[str, Any]) -> Dividend:
    instrument = parse_instrument(item.get("instrument"))
    return Dividend(
        reference=item.get("reference") or "",
        ticker=item.get("ticker") or (instrument.ticker if instrument else ""),
        dividend_type=item.get("type") or "",
        quantity=to_decimal(item.get("quantity", 0)),
        amount=money(item.get("amount", 0), item.get("currency")),
        gross_amount_per_share=to_decimal(item.get("grossAmountPerShare", 0)),
        ticker_currency=item.get("tickerCurrency") or None,
        paid_on=parse_datetime(item.get("paidOn")),
        instrument=instrument,
    )
