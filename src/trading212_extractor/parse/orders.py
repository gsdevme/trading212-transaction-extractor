"""Parse the history/orders endpoint into Order records.

Each item is ``{"fill": {...}, "order": {...}}``. The fill carries the executed
price/quantity and a ``walletImpact`` block (net value, fx rate, taxes); the
order carries identity, side, type, status, and the instrument.
"""

from __future__ import annotations

from typing import Any

from trading212_extractor.model import Money, Order, ParseError, TaxCharge
from trading212_extractor.parse.common import (
    money,
    page_items,
    parse_datetime,
    parse_instrument,
    to_decimal,
)


def parse_orders(payload: dict[str, Any]) -> list[Order]:
    """Parse a history/orders page into a list of Orders."""
    try:
        return [_parse_order(item) for item in page_items(payload)]
    except (KeyError, TypeError) as exc:
        raise ParseError(f"malformed order item: {exc}") from exc


def _parse_order(item: dict[str, Any]) -> Order:
    order = item.get("order") or {}
    fill = item.get("fill") or {}
    if not order:
        raise ParseError("order item missing 'order' node")

    order_id = order.get("id")
    if order_id is None:
        raise ParseError("order item missing order id")

    impact = fill.get("walletImpact") or {}
    account_currency = impact.get("currency")
    instrument = parse_instrument(order.get("instrument"))
    price_currency = (instrument.currency if instrument else None) or account_currency or ""

    return Order(
        order_id=int(order_id),
        fill_id=int(fill["id"]) if fill.get("id") is not None else None,
        ticker=order.get("ticker") or (instrument.ticker if instrument else ""),
        side=order.get("side") or "",
        order_type=order.get("type") or "",
        status=order.get("status") or "",
        fill_type=fill.get("type") or "",
        trading_method=fill.get("tradingMethod") or "",
        quantity=to_decimal(fill.get("quantity", order.get("filledQuantity", 0))),
        fill_price=Money(amount=to_decimal(fill.get("price", 0)), currency=price_currency),
        net_value=_net_value(impact, account_currency),
        fx_rate=to_decimal(impact["fxRate"]) if impact.get("fxRate") is not None else None,
        filled_at=parse_datetime(fill.get("filledAt")),
        created_at=parse_datetime(order.get("createdAt")),
        instrument=instrument,
        taxes=[_parse_tax(t) for t in impact.get("taxes") or []],
    )


def _net_value(impact: dict[str, Any], account_currency: Any) -> Money:
    if impact.get("netValue") is None or not account_currency:
        return Money(amount=to_decimal(impact.get("netValue", 0)), currency=account_currency or "")
    return money(impact["netValue"], account_currency)


def _parse_tax(node: dict[str, Any]) -> TaxCharge:
    # Trading212 reports the charged monetary amount in ``quantity``.
    return TaxCharge(
        name=node.get("name") or "",
        amount=to_decimal(node.get("quantity", 0)),
        currency=node.get("currency") or None,
        charged_at=parse_datetime(node.get("chargedAt")),
    )
