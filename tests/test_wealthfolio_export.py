"""Tests for the Wealthfolio exporter mapping (the richest module)."""

from __future__ import annotations

import csv
import json
from decimal import Decimal
from pathlib import Path
from typing import Any

import pytest

from trading212_extractor.export.wealthfolio import (
    COLUMNS,
    WealthfolioExport,
    account_slug,
    build_rows,
    write_csv,
    write_csv_per_account,
)
from trading212_extractor.model import AccountHistory, Money, Order, TaxCharge
from trading212_extractor.parse.dividends import parse_dividends
from trading212_extractor.parse.orders import parse_orders
from trading212_extractor.parse.transactions import parse_transactions

FIXTURES = Path(__file__).parent / "fixtures"


def _load(name: str) -> dict[str, Any]:
    data: dict[str, Any] = json.loads((FIXTURES / name).read_text())
    return data


def _history(account: str = "ISA") -> AccountHistory:
    return AccountHistory(
        account=account,
        orders=parse_orders(_load("orders_page1.json")),
        dividends=parse_dividends(_load("dividends_page1.json")),
        transactions=parse_transactions(_load("transactions_page1.json")),
    )


def _by_activity(export: WealthfolioExport) -> dict[str, list[dict[str, str]]]:
    grouped: dict[str, list[dict[str, str]]] = {}
    for row in export.rows:
        grouped.setdefault(row["activityType"], []).append(row)
    return grouped


def test_trade_orders_map_to_buy_and_sell() -> None:
    export = build_rows([_history()])
    grouped = _by_activity(export)

    assert len(grouped["BUY"]) == 1
    assert len(grouped["SELL"]) == 1
    buy = grouped["BUY"][0]
    assert buy["quantity"] == "2.0"
    assert buy["unitPrice"] == "175.25"
    # 0.42 GBP account-currency fee converted into the USD row currency via fxRate.
    assert buy["fee"] == "0.5371"
    assert buy["account"] == "ISA"


def test_non_trade_fill_is_reported_and_omitted() -> None:
    export = build_rows([_history()])

    assert any("STOCK_SPLIT" in note for note in export.unmapped)
    # Only the two TRADE fills produced BUY/SELL rows.
    trade_rows = [r for r in export.rows if r["activityType"] in {"BUY", "SELL"}]
    assert len(trade_rows) == 2


def test_symbol_uses_map_then_fallback_and_keeps_isin() -> None:
    export = build_rows([_history()], ticker_symbol_map={"AAPL_US_EQ": "AAPL"})
    buy = _by_activity(export)["BUY"][0]

    assert buy["symbol"] == "AAPL"  # mapped
    assert buy["isin"] == "US0378331005"  # ISIN kept separately

    sell = _by_activity(export)["SELL"][0]
    assert sell["symbol"] == "VUAG"  # fallback: suffix stripped, no map entry


def test_dividend_maps_to_net_amount_no_tax_split() -> None:
    export = build_rows([_history()])
    dividends = _by_activity(export)["DIVIDEND"]

    assert len(dividends) == 2  # both dividend items, incl. the INTEREST-type one
    first = next(d for d in dividends if d["comment"] == "DIV-0001")
    assert first["amount"] == "3.71"  # net amount
    assert first["symbol"] == "AAPL"
    assert first["subtype"] == "ORDINARY"
    # No TAX activity is fabricated (API exposes no withholding figure).
    assert "TAX" not in _by_activity(export)


def test_transaction_enum_classification() -> None:
    export = build_rows([_history()])
    grouped = _by_activity(export)

    assert len(grouped["DEPOSIT"]) == 1
    assert len(grouped["WITHDRAWAL"]) == 1
    assert len(grouped["FEE"]) == 1
    # TRANSFER resolves to IN/OUT by amount sign.
    assert len(grouped["TRANSFER_IN"]) == 1
    assert len(grouped["TRANSFER_OUT"]) == 1


def test_unknown_transaction_type_reported_and_omitted() -> None:
    export = build_rows([_history()])

    assert any("CARD_CASHBACK" in note for note in export.unmapped)
    assert all("CASHBACK" not in r["comment"] for r in export.rows)


def test_cash_rows_use_cash_symbol_and_positive_amount() -> None:
    export = build_rows([_history()])
    deposit = _by_activity(export)["DEPOSIT"][0]

    assert deposit["symbol"] == "$CASH-GBP"
    assert deposit["quantity"] == "1"
    assert deposit["unitPrice"] == "1"
    assert deposit["amount"] == "1000.0"

    withdrawal = _by_activity(export)["WITHDRAWAL"][0]
    assert withdrawal["amount"] == "250.0"  # abs of -250.0


@pytest.mark.parametrize(
    ("name", "slug"),
    [
        ("Stocks and Shares ISA", "stocks-and-shares-isa"),
        ("Invest", "invest"),
        ("SIPP #1", "sipp-1"),
        ("", "account"),
    ],
)
def test_account_slug(name: str, slug: str) -> None:
    assert account_slug(name) == slug


def test_write_csv_per_account_splits_by_account(tmp_path: Path) -> None:
    isa = build_rows([_history("ISA")]).rows
    invest = build_rows([_history("Invest")]).rows

    paths = write_csv_per_account(isa + invest, tmp_path)

    names = sorted(p.name for p in paths)
    assert names == ["wealthfolio_invest.csv", "wealthfolio_isa.csv"]


def test_write_csv_header_and_roundtrip(tmp_path: Path) -> None:
    rows = build_rows([_history()]).rows
    out = tmp_path / "wealthfolio.csv"

    write_csv(rows, out)

    with out.open() as fh:
        reader = csv.DictReader(fh)
        assert reader.fieldnames == COLUMNS
        loaded = list(reader)
    assert len(loaded) == len(rows)


def test_write_csv_sorts_by_date_then_cash_safe_activity_order(tmp_path: Path) -> None:
    rows = [
        {**dict.fromkeys(COLUMNS, ""), "date": "2024-01-02", "activityType": "BUY"},
        {**dict.fromkeys(COLUMNS, ""), "date": "2024-01-01", "activityType": "BUY"},
        {**dict.fromkeys(COLUMNS, ""), "date": "2024-01-01", "activityType": "FEE"},
        {**dict.fromkeys(COLUMNS, ""), "date": "2024-01-01", "activityType": "SELL"},
        {**dict.fromkeys(COLUMNS, ""), "date": "2024-01-01", "activityType": "DIVIDEND"},
        {**dict.fromkeys(COLUMNS, ""), "date": "2024-01-01", "activityType": "DEPOSIT"},
        {**dict.fromkeys(COLUMNS, ""), "date": "2024-01-01", "activityType": "TRANSFER_IN"},
        {**dict.fromkeys(COLUMNS, ""), "date": "2024-01-01", "activityType": "WITHDRAWAL"},
        {**dict.fromkeys(COLUMNS, ""), "date": "2024-01-01", "activityType": "TRANSFER_OUT"},
    ]
    out = tmp_path / "wealthfolio.csv"

    write_csv(rows, out)

    loaded = list(csv.DictReader(out.open()))
    assert [(r["date"], r["activityType"]) for r in loaded] == [
        ("2024-01-01", "TRANSFER_IN"),
        ("2024-01-01", "DEPOSIT"),
        ("2024-01-01", "DIVIDEND"),
        ("2024-01-01", "SELL"),
        ("2024-01-01", "FEE"),
        ("2024-01-01", "WITHDRAWAL"),
        ("2024-01-01", "TRANSFER_OUT"),
        ("2024-01-01", "BUY"),
        ("2024-01-02", "BUY"),
    ]


def test_amount_uses_decimal_math() -> None:
    export = build_rows([_history()])
    buy = _by_activity(export)["BUY"][0]
    # 2.0 * 175.25 with Decimal precision, absolute value.
    assert Decimal(buy["amount"]) == Decimal("350.50")


def _usd_order(taxes: list[TaxCharge], *, fx_rate: Decimal | None = Decimal("0.782")) -> Order:
    """A USD-denominated BUY fill in a GBP account (row currency != account currency)."""
    return Order(
        order_id=1,
        fill_id=1,
        ticker="AAPL_US_EQ",
        side="BUY",
        order_type="MARKET",
        status="FILLED",
        fill_type="TRADE",
        trading_method="TOTV",
        quantity=Decimal("2"),
        fill_price=Money(amount=Decimal("175.25"), currency="USD"),
        net_value=Money(amount=Decimal("-274.19"), currency="GBP"),
        fx_rate=fx_rate,
        filled_at=None,
        created_at=None,
        instrument=None,
        taxes=taxes,
    )


def test_account_currency_fee_converted_to_row_currency() -> None:
    order = _usd_order([TaxCharge("CURRENCY_CONVERSION_FEE", Decimal("0.42"), "GBP", None)])
    export = build_rows([AccountHistory(account="ISA", orders=[order])])

    row = export.rows[0]
    assert row["currency"] == "USD"
    assert row["fee"] == "0.5371"  # 0.42 GBP / 0.782
    assert export.fee_warnings == []


def test_row_currency_fee_kept_as_is() -> None:
    order = _usd_order([TaxCharge("FINRA_FEE", Decimal("0.10"), "USD", None)])
    export = build_rows([AccountHistory(account="ISA", orders=[order])])

    assert export.rows[0]["fee"] == "0.10"  # already in the row currency, no conversion
    assert export.fee_warnings == []


def test_unconvertible_fee_currency_is_reported_and_omitted() -> None:
    order = _usd_order([TaxCharge("MYSTERY_FEE", Decimal("1.00"), "EUR", None)])
    export = build_rows([AccountHistory(account="ISA", orders=[order])])

    assert export.rows[0]["fee"] == "0"  # EUR fee has no place in a USD row
    assert any("EUR" in note for note in export.fee_warnings)


def test_account_currency_fee_without_fx_rate_is_reported() -> None:
    order = _usd_order(
        [TaxCharge("CURRENCY_CONVERSION_FEE", Decimal("0.42"), "GBP", None)], fx_rate=None
    )
    export = build_rows([AccountHistory(account="ISA", orders=[order])])

    assert export.rows[0]["fee"] == "0"  # cannot convert GBP->USD without an fxRate
    assert any("GBP" in note for note in export.fee_warnings)


def test_write_csv_per_account_disambiguates_slug_collisions(tmp_path: Path) -> None:
    # "ISA 1" and "ISA-1" are distinct accounts that both slug to "isa-1".
    first = build_rows([_history("ISA 1")]).rows
    second = build_rows([_history("ISA-1")]).rows

    paths = write_csv_per_account(first + second, tmp_path)

    names = sorted(p.name for p in paths)
    assert names == ["wealthfolio_isa-1-2.csv", "wealthfolio_isa-1.csv"]
    # Both files exist: neither account overwrote the other.
    assert len(paths) == 2
    assert all(p.exists() for p in paths)
