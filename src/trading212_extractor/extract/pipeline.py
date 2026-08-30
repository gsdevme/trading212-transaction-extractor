"""Orchestrate extraction: paginate each history endpoint per account, dedupe.

The pipeline talks to a small ``HistoryApi`` protocol (a single ``get(path)``),
so it is unit tested with a fake serving recorded fixtures and driven by the
real :class:`~trading212_extractor.api.client.Trading212Client` at runtime.

Full history = start at each endpoint's base path and follow ``nextPagePath``
until it is null. Trading212 issues one API key per account, so each account is
extracted independently and every record is labelled with the account name.
"""

from __future__ import annotations

import logging
from collections.abc import Callable
from typing import Any, Protocol

from trading212_extractor.model import AccountHistory
from trading212_extractor.parse.common import next_page_path
from trading212_extractor.parse.dividends import parse_dividends
from trading212_extractor.parse.orders import parse_orders
from trading212_extractor.parse.transactions import parse_transactions

logger = logging.getLogger("trading212_extractor.pipeline")

ORDERS_PATH = "/api/v0/equity/history/orders"
DIVIDENDS_PATH = "/api/v0/equity/history/dividends"
TRANSACTIONS_PATH = "/api/v0/equity/history/transactions"

# Max items per page (the API caps ``limit`` at 50).
PAGE_LIMIT = 50
# Safety valve against a malformed nextPagePath loop.
MAX_PAGES = 100_000


class HistoryApi(Protocol):
    def get(self, path: str) -> dict[str, Any]: ...


def _paginate[T](
    api: HistoryApi,
    base_path: str,
    parse: Callable[[dict[str, Any]], list[T]],
) -> list[T]:
    """Follow cursor pagination from ``base_path``, parsing every page."""
    records: list[T] = []
    path: str | None = f"{base_path}?limit={PAGE_LIMIT}"
    for _ in range(MAX_PAGES):
        if path is None:
            return records
        payload = api.get(path)
        records.extend(parse(payload))
        path = next_page_path(payload)
    raise RuntimeError(f"pagination exceeded {MAX_PAGES} pages for {base_path}")


def extract_account(api: HistoryApi, account: str) -> AccountHistory:
    """Pull one account's full orders, dividends, and transactions history."""
    logger.info("extracting account %s", account)

    orders = _dedupe(
        _paginate(api, ORDERS_PATH, parse_orders),
        # (order_id, fill_id) identifies a fill; when fill_id is absent, fall back
        # to the record's content so distinct fill-less fills are not collapsed.
        key=lambda o: (o.order_id, o.fill_id) if o.fill_id is not None else ("order", repr(o)),
    )
    dividends = _dedupe(
        _paginate(api, DIVIDENDS_PATH, parse_dividends),
        key=lambda d: d.reference or repr(d),
    )
    transactions = _dedupe(
        _paginate(api, TRANSACTIONS_PATH, parse_transactions),
        key=lambda t: t.reference or repr(t),
    )

    logger.info(
        "account %s: %d orders, %d dividends, %d transactions",
        account,
        len(orders),
        len(dividends),
        len(transactions),
    )
    return AccountHistory(
        account=account,
        orders=orders,
        dividends=dividends,
        transactions=transactions,
    )


def _dedupe[T](records: list[T], *, key: Callable[[T], Any]) -> list[T]:
    seen: set[Any] = set()
    unique: list[T] = []
    for record in records:
        marker = key(record)
        if marker not in seen:
            seen.add(marker)
            unique.append(record)
    return unique


# Re-exported for the CLI/tests to build a per-account API.
__all__ = [
    "DIVIDENDS_PATH",
    "ORDERS_PATH",
    "TRANSACTIONS_PATH",
    "HistoryApi",
    "extract_account",
]
