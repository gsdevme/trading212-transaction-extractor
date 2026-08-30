"""Domain model: typed records the parsers produce from Trading212 API JSON.

Money is always ``Decimal`` (never float). Records stay close to the source
shape of the public REST API (https://docs.trading212.com/api); normalisation
into export rows happens in the export layer.

The history endpoints return amounts as JSON numbers with an ISO-4217 currency
*string* (unlike the sibling Vanguard extractor, which uses an integer enum).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from decimal import Decimal


class ParseError(ValueError):
    """Raised when an API payload does not match the expected shape."""


@dataclass(frozen=True, slots=True)
class Money:
    amount: Decimal
    currency: str


@dataclass(frozen=True, slots=True)
class Instrument:
    """The instrument node embedded in order and dividend items."""

    ticker: str
    isin: str | None
    name: str | None
    currency: str | None


@dataclass(frozen=True, slots=True)
class TaxCharge:
    """A tax/fee line from a fill's ``walletImpact.taxes[]``.

    Trading212 reports the charged value in ``quantity`` (a monetary amount,
    despite the field name), with an enum ``name`` such as ``STAMP_DUTY`` or
    ``CURRENCY_CONVERSION_FEE``.
    """

    name: str
    amount: Decimal
    currency: str | None
    charged_at: datetime | None


@dataclass(frozen=True, slots=True)
class Order:
    """A filled historical order (``{fill, order}``) from history/orders.

    One item is one fill; a single logical order may fill in several items.
    Identity is ``(order_id, fill_id)``.
    """

    order_id: int
    fill_id: int | None
    ticker: str
    side: str  # "BUY" | "SELL"
    order_type: str  # MARKET | LIMIT | STOP | STOP_LIMIT
    status: str  # FILLED | PARTIALLY_FILLED | ...
    fill_type: str  # TRADE | STOCK_SPLIT | FOP | ...
    trading_method: str  # TOTV | OTC
    quantity: Decimal  # executed quantity (fill.quantity)
    fill_price: Money  # per-unit price, in the instrument's currency
    net_value: Money  # walletImpact.netValue, signed, in account currency
    fx_rate: Decimal | None
    filled_at: datetime | None
    created_at: datetime | None
    instrument: Instrument | None
    taxes: list[TaxCharge] = field(default_factory=list)

    @property
    def is_buy(self) -> bool:
        return self.side == "BUY"

    @property
    def is_sell(self) -> bool:
        return self.side == "SELL"

    @property
    def is_trade(self) -> bool:
        """True for ordinary trades; False for corporate-action fills."""
        return self.fill_type == "TRADE"

    @property
    def fees_total(self) -> Decimal:
        return sum((tax.amount for tax in self.taxes), Decimal("0"))


@dataclass(frozen=True, slots=True)
class Dividend:
    """A paid dividend from history/dividends.

    ``amount`` is the net cash received in the account's primary currency;
    ``gross_amount_per_share`` is in the instrument's currency. The API exposes
    no withholding-tax breakdown, so exporters emit the net amount only.
    """

    reference: str
    ticker: str
    dividend_type: str  # ORDINARY | INTEREST | BONUS | ...
    quantity: Decimal
    amount: Money  # net, account currency
    gross_amount_per_share: Decimal
    ticker_currency: str | None
    paid_on: datetime | None
    instrument: Instrument | None


@dataclass(frozen=True, slots=True)
class Transaction:
    """A cash movement from history/transactions.

    ``type`` is one of ``DEPOSIT``, ``WITHDRAW``, ``FEE``, ``TRANSFER``.
    ``amount`` is signed, in the transaction's own currency.
    """

    reference: str
    type: str
    amount: Money
    date_time: datetime | None


@dataclass(frozen=True, slots=True)
class TradableInstrument:
    """A row from metadata/instruments — the symbology source of truth."""

    ticker: str
    isin: str | None
    name: str | None
    short_name: str | None
    currency: str | None
    type: str | None


@dataclass(frozen=True, slots=True)
class AccountHistory:
    """All history parsed for a single Trading212 account (one API key)."""

    account: str
    orders: list[Order] = field(default_factory=list)
    dividends: list[Dividend] = field(default_factory=list)
    transactions: list[Transaction] = field(default_factory=list)
