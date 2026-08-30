"""Tests for ticker symbology normalisation and the symbol-map loader."""

from __future__ import annotations

from pathlib import Path

import pytest

from trading212_extractor.symbology import (
    TickerSymbolMapError,
    load_ticker_symbol_map,
    strip_ticker_suffix,
    to_yahoo_symbol,
)


@pytest.mark.parametrize(
    ("ticker", "expected"),
    [
        ("AAPL_US_EQ", "AAPL"),
        ("VUAG_EQ", "VUAG"),
        ("BARC_EQ", "BARC"),
        ("NOUNDERSCORE", "NOUNDERSCORE"),
    ],
)
def test_strip_ticker_suffix(ticker: str, expected: str) -> None:
    assert strip_ticker_suffix(ticker) == expected


def test_to_yahoo_symbol_prefers_mapping() -> None:
    assert to_yahoo_symbol("VUAG_EQ", {"VUAG_EQ": "VUAG.L"}) == "VUAG.L"


def test_to_yahoo_symbol_falls_back_to_suffix_strip() -> None:
    assert to_yahoo_symbol("AAPL_US_EQ", {}) == "AAPL"


def test_to_yahoo_symbol_falls_back_when_ticker_absent_from_map() -> None:
    assert to_yahoo_symbol("MSFT_US_EQ", {"AAPL_US_EQ": "AAPL"}) == "MSFT"


def test_load_ticker_symbol_map_missing_file_is_empty(tmp_path: Path) -> None:
    assert load_ticker_symbol_map(tmp_path / "missing.json") == {}


def test_load_ticker_symbol_map_reads_string_pairs(tmp_path: Path) -> None:
    path = tmp_path / "ticker-symbol-map.json"
    path.write_text('{"VUAG_EQ": "VUAG.L"}', encoding="utf-8")

    assert load_ticker_symbol_map(path) == {"VUAG_EQ": "VUAG.L"}


@pytest.mark.parametrize(
    "contents",
    [
        "not json",
        "[]",
        '{"": "AAPL"}',
        '{"AAPL_US_EQ": ""}',
        '{"AAPL_US_EQ": 123}',
    ],
)
def test_load_ticker_symbol_map_rejects_invalid_content(tmp_path: Path, contents: str) -> None:
    path = tmp_path / "ticker-symbol-map.json"
    path.write_text(contents, encoding="utf-8")

    with pytest.raises(TickerSymbolMapError, match="ticker symbol mapping"):
        load_ticker_symbol_map(path)
