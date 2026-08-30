"""Shared helpers for turning Trading212 JSON values into domain types."""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal, InvalidOperation
from typing import Any

from trading212_extractor.model import Instrument, Money, ParseError


def to_decimal(value: Any) -> Decimal:
    """Parse a JSON number into Decimal via str (avoids binary-float noise)."""
    try:
        return Decimal(str(value))
    except (InvalidOperation, TypeError) as exc:
        raise ParseError(f"not a number: {value!r}") from exc


def money(amount: Any, currency: Any) -> Money:
    """Build Money from a numeric amount and an ISO-4217 currency string."""
    if not isinstance(currency, str) or not currency.strip():
        raise ParseError(f"missing or invalid currency: {currency!r}")
    return Money(amount=to_decimal(amount), currency=currency)


def parse_datetime(value: Any) -> datetime | None:
    """Parse an ISO-8601 timestamp; blank/None -> None.

    Trading212 emits values such as ``2024-01-15T10:30:00.000+02:00`` and
    ``2024-01-15T10:30:00Z``; both are accepted.
    """
    if not value:
        return None
    text = str(value)
    if text.endswith("Z"):
        text = f"{text[:-1]}+00:00"
    try:
        return datetime.fromisoformat(text)
    except ValueError as exc:
        raise ParseError(f"not an ISO datetime: {value!r}") from exc


def parse_instrument(node: Any) -> Instrument | None:
    """Parse the ``instrument`` node embedded in orders and dividends."""
    if not isinstance(node, dict):
        return None
    ticker = node.get("ticker")
    if not isinstance(ticker, str) or not ticker:
        return None
    return Instrument(
        ticker=ticker,
        isin=node.get("isin") or None,
        name=node.get("name") or None,
        currency=node.get("currency") or None,
    )


def page_items(payload: dict[str, Any]) -> list[dict[str, Any]]:
    """Return the ``items`` array from a paginated response envelope."""
    try:
        items = payload["items"]
    except (KeyError, TypeError) as exc:
        raise ParseError(f"missing items in paginated response: {exc}") from exc
    if items is None:
        return []
    if not isinstance(items, list):
        raise ParseError(f"items must be a list, got {type(items).__name__}")
    return items


def next_page_path(payload: dict[str, Any]) -> str | None:
    """Return ``nextPagePath`` (None ends pagination)."""
    path = payload.get("nextPagePath")
    if path is None or (isinstance(path, str) and not path.strip()):
        return None
    if not isinstance(path, str):
        raise ParseError(f"nextPagePath must be a string, got {type(path).__name__}")
    return path
