"""Tests for command-level integration (the offline convert path)."""

from __future__ import annotations

import csv
import json
from pathlib import Path
from typing import Any

from trading212_extractor import cli
from trading212_extractor.config import RunConfig
from trading212_extractor.export import raw_csv
from trading212_extractor.model import AccountHistory
from trading212_extractor.parse.dividends import parse_dividends
from trading212_extractor.parse.orders import parse_orders
from trading212_extractor.parse.transactions import parse_transactions

FIXTURES = Path(__file__).parent / "fixtures"


def _load(name: str) -> dict[str, Any]:
    data: dict[str, Any] = json.loads((FIXTURES / name).read_text())
    return data


def _write_raw(path: Path, account: str = "ISA") -> None:
    history = AccountHistory(
        account=account,
        orders=parse_orders(_load("orders_page1.json")),
        dividends=parse_dividends(_load("dividends_page1.json")),
        transactions=parse_transactions(_load("transactions_page1.json")),
    )
    raw_csv.write_csv(raw_csv.build_rows([history]), path)


def test_convert_rebuilds_wealthfolio_from_raw(tmp_path: Path) -> None:
    raw_path = tmp_path / "raw.csv"
    mapping_path = tmp_path / "ticker-symbol-map.json"
    mapping_path.write_text('{"VUAG_EQ": "VUAG.L"}', encoding="utf-8")
    _write_raw(raw_path)
    config = RunConfig(output_dir=tmp_path / "out", ticker_symbol_map_path=mapping_path)

    result = cli._run_convert(config, raw_path)

    assert result == 0
    out = tmp_path / "out" / "wealthfolio_isa.csv"
    rows = list(csv.DictReader(out.open()))
    assert any(r["symbol"] == "VUAG.L" for r in rows)  # mapping applied
    assert any(r["activityType"] == "DIVIDEND" for r in rows)


def test_convert_missing_input_returns_2(tmp_path: Path) -> None:
    config = RunConfig(output_dir=tmp_path / "out")

    result = cli._run_convert(config, tmp_path / "nope.csv")

    assert result == 2


def test_convert_reports_malformed_raw_csv(tmp_path: Path, monkeypatch: Any, caplog: Any) -> None:
    raw_path = tmp_path / "raw.csv"
    with raw_path.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=raw_csv.COLUMNS)
        writer.writeheader()
        bad = dict.fromkeys(raw_csv.COLUMNS, "")
        # A valid order kind but a non-numeric order_id: must exit 2, not crash.
        bad.update(
            {
                "kind": "order",
                "order_id": "NaN",
                "quantity": "1",
                "unit_price": "1",
                "net_value": "0",
                "currency": "GBP",
            }
        )
        writer.writerow(bad)
    config = RunConfig(output_dir=tmp_path / "out")
    monkeypatch.setattr(cli, "load_run_config", lambda **_kwargs: config)

    result = cli.main(["convert", "--input", str(raw_path)])

    assert result == 2
    assert "malformed order row" in caplog.text


def test_convert_reports_invalid_ticker_symbol_map(
    tmp_path: Path, monkeypatch: Any, caplog: Any
) -> None:
    raw_path = tmp_path / "raw.csv"
    mapping_path = tmp_path / "ticker-symbol-map.json"
    mapping_path.write_text("not json", encoding="utf-8")
    _write_raw(raw_path)
    config = RunConfig(output_dir=tmp_path / "out", ticker_symbol_map_path=mapping_path)
    monkeypatch.setattr(cli, "load_run_config", lambda **_kwargs: config)

    result = cli.main(["convert", "--input", str(raw_path)])

    assert result == 2
    assert "cannot load ticker symbol mapping" in caplog.text
