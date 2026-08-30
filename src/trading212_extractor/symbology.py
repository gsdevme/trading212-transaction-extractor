"""Normalise Trading212 tickers to Wealthfolio/Yahoo Finance symbols.

Trading212 uses composite tickers like ``AAPL_US_EQ`` or ``VUAG_EQ``. Yahoo
Finance uses ``AAPL`` or ``VUAG.L``. The authoritative mapping is the editable
root ``ticker-symbol-map.json`` (Trading212 ticker -> Yahoo symbol); tickers
without an entry fall back to a suffix strip that yields the bare base symbol.

The fallback is best-effort: it cannot infer a Yahoo exchange suffix (``.L``,
``.DE`` ...), so non-US listings usually need an explicit map entry. The ISIN
is always retained separately by the exporters, independent of this mapping.
"""

from __future__ import annotations

import json
from collections.abc import Mapping
from pathlib import Path


class TickerSymbolMapError(ValueError):
    """Raised when the ticker-symbol mapping file is unusable."""


def load_ticker_symbol_map(path: Path) -> dict[str, str]:
    """Load a Trading212-ticker to Yahoo-symbol mapping from JSON.

    A missing file is an empty mapping. Content must be a JSON object of
    non-empty string pairs; anything else raises ``TickerSymbolMapError``.
    """
    try:
        raw: object = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return {}
    except (OSError, json.JSONDecodeError) as exc:
        raise TickerSymbolMapError(f"cannot load ticker symbol mapping from {path}: {exc}") from exc

    if not isinstance(raw, dict):
        raise TickerSymbolMapError(f"ticker symbol mapping in {path} must be a JSON object")

    mapping: dict[str, str] = {}
    for ticker, symbol in raw.items():
        if (
            not isinstance(ticker, str)
            or not ticker.strip()
            or not isinstance(symbol, str)
            or not symbol.strip()
        ):
            raise TickerSymbolMapError(
                f"ticker symbol mapping in {path} must contain non-empty string pairs"
            )
        mapping[ticker] = symbol
    return mapping


def strip_ticker_suffix(ticker: str) -> str:
    """Return the bare base symbol from a Trading212 ticker.

    ``AAPL_US_EQ`` -> ``AAPL``; ``VUAG_EQ`` -> ``VUAG``. A ticker with no
    underscore is returned unchanged.
    """
    base = ticker.split("_", 1)[0]
    return base or ticker


def to_yahoo_symbol(ticker: str, mapping: Mapping[str, str]) -> str:
    """Resolve a Trading212 ticker to a Yahoo symbol.

    Uses the explicit mapping when present, otherwise the suffix-strip fallback.
    """
    mapped = mapping.get(ticker)
    if mapped:
        return mapped
    return strip_ticker_suffix(ticker)
