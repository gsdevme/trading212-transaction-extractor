"""Parse the metadata/instruments endpoint into TradableInstrument records.

This endpoint returns a bare JSON array (no pagination envelope) and is the
symbology source of truth: ticker -> isin, currency, name, type.
"""

from __future__ import annotations

from typing import Any

from trading212_extractor.model import ParseError, TradableInstrument


def parse_instruments(payload: Any) -> list[TradableInstrument]:
    """Parse the metadata/instruments array into TradableInstruments."""
    if not isinstance(payload, list):
        raise ParseError(f"instruments payload must be a list, got {type(payload).__name__}")
    try:
        return [_parse_instrument(row) for row in payload]
    except (KeyError, TypeError) as exc:
        raise ParseError(f"malformed instrument row: {exc}") from exc


def _parse_instrument(row: dict[str, Any]) -> TradableInstrument:
    ticker = row.get("ticker")
    if not isinstance(ticker, str) or not ticker:
        raise ParseError("instrument row missing ticker")
    return TradableInstrument(
        ticker=ticker,
        isin=row.get("isin") or None,
        name=row.get("name") or None,
        short_name=row.get("shortName") or None,
        currency=row.get("currencyCode") or None,
        type=row.get("type") or None,
    )
