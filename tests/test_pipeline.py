"""Test the extraction pipeline with a fake API (no network)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from trading212_extractor.extract.pipeline import (
    DIVIDENDS_PATH,
    ORDERS_PATH,
    TRANSACTIONS_PATH,
    extract_account,
)

FIXTURES = Path(__file__).parent / "fixtures"


def _load(name: str) -> dict[str, Any]:
    data: dict[str, Any] = json.loads((FIXTURES / name).read_text())
    return data


class FakeApi:
    """Serves fixtures by path; single page per endpoint."""

    def __init__(self) -> None:
        self.calls: list[str] = []
        self._pages = {
            ORDERS_PATH: _load("orders_page1.json"),
            DIVIDENDS_PATH: _load("dividends_page1.json"),
            TRANSACTIONS_PATH: _load("transactions_page1.json"),
        }

    def get(self, path: str) -> dict[str, Any]:
        self.calls.append(path)
        for base, payload in self._pages.items():
            if path.startswith(base):
                return payload
        raise AssertionError(path)


def test_extract_account_aggregates_all_endpoints() -> None:
    api = FakeApi()

    history = extract_account(api, "ISA")

    assert history.account == "ISA"
    assert len(history.orders) == 3
    assert len(history.dividends) == 2
    assert len(history.transactions) == 6
    # Started each endpoint at its base path with a limit.
    assert any(c.startswith(ORDERS_PATH) and "limit=50" in c for c in api.calls)


class PaginatingApi:
    """Serves a two-page transactions endpoint, one page per fixture."""

    def __init__(self) -> None:
        self.calls: list[str] = []
        self.p1 = _load("transactions_p1.json")
        self.p2 = _load("transactions_p2.json")

    def get(self, path: str) -> dict[str, Any]:
        self.calls.append(path)
        if path.startswith(TRANSACTIONS_PATH):
            return self.p2 if "cursor=abc123" in path else self.p1
        return {"items": [], "nextPagePath": None}


def test_extract_account_follows_next_page_path() -> None:
    api = PaginatingApi()

    history = extract_account(api, "ISA")

    assert [t.reference for t in history.transactions] == ["TXN-0001", "TXN-0002"]
    # Followed the nextPagePath cursor for the second page.
    assert any("cursor=abc123" in c for c in api.calls)


class DuplicatingApi(FakeApi):
    """Returns the same fixtures again on a repeated cursor to test dedup."""

    def get(self, path: str) -> dict[str, Any]:
        payload = super().get(path)
        # First orders page points to a second page that repeats the same items.
        if path == f"{ORDERS_PATH}?limit=50":
            return {**payload, "nextPagePath": f"{ORDERS_PATH}?limit=50&cursor=repeat"}
        if path.startswith(ORDERS_PATH) and "cursor=repeat" in path:
            return {**self._pages[ORDERS_PATH], "nextPagePath": None}
        return payload


def test_extract_account_dedupes_orders_by_id_and_fill() -> None:
    api = DuplicatingApi()

    history = extract_account(api, "ISA")

    # The repeated page's identical (order_id, fill_id) pairs are dropped.
    assert len(history.orders) == 3


class _StubApi:
    """Serves a single explicit page per endpoint."""

    def __init__(
        self,
        orders: list[dict[str, Any]] | None = None,
        dividends: list[dict[str, Any]] | None = None,
    ) -> None:
        self._pages: dict[str, dict[str, Any]] = {
            ORDERS_PATH: {"items": orders or [], "nextPagePath": None},
            DIVIDENDS_PATH: {"items": dividends or [], "nextPagePath": None},
            TRANSACTIONS_PATH: {"items": [], "nextPagePath": None},
        }

    def get(self, path: str) -> dict[str, Any]:
        for base, payload in self._pages.items():
            if path.startswith(base):
                return payload
        raise AssertionError(path)


def _split_order(order_id: int, filled_at: str) -> dict[str, Any]:
    # A corporate-action fill has no fill id (fill_id parses to None).
    return {
        "fill": {
            "type": "STOCK_SPLIT",
            "quantity": 1.0,
            "price": 0.0,
            "filledAt": filled_at,
            "walletImpact": {"currency": "GBP", "netValue": 0.0},
        },
        "order": {"id": order_id, "side": "BUY", "status": "FILLED", "type": "MARKET"},
    }


def test_dedupe_keeps_distinct_fill_less_fills() -> None:
    # Two distinct fills share order_id with no fill_id; the third repeats the first.
    api = _StubApi(
        orders=[
            _split_order(700, "2024-01-01T00:00:00Z"),
            _split_order(700, "2024-02-02T00:00:00Z"),
            _split_order(700, "2024-01-01T00:00:00Z"),
        ]
    )

    history = extract_account(api, "ISA")

    # The two distinct fill-less fills survive; only the exact duplicate is dropped.
    assert len(history.orders) == 2


def test_dedupe_blank_reference_records_by_content() -> None:
    dividend = {
        "reference": "",
        "ticker": "AAPL_US_EQ",
        "type": "ORDINARY",
        "quantity": 1.0,
        "amount": 1.0,
        "currency": "GBP",
        "grossAmountPerShare": 1.0,
        "paidOn": "2024-01-01T00:00:00Z",
    }
    api = _StubApi(dividends=[dict(dividend), dict(dividend)])

    history = extract_account(api, "ISA")

    # Identical dividends with a blank reference collapse instead of being kept as two.
    assert len(history.dividends) == 1
