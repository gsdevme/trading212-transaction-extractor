"""Command-line entry point.

Subcommands:
  run       Pull every configured account's full history -> raw + Wealthfolio CSVs.
  convert   Rebuild the Wealthfolio CSVs from an existing raw CSV (no network).
"""

from __future__ import annotations

import argparse
import logging
import sys
import time
from collections.abc import Iterable, Sequence
from pathlib import Path

from dotenv import load_dotenv

from trading212_extractor import __version__
from trading212_extractor.api.client import ApiError, AuthError, Trading212Client
from trading212_extractor.api.ratelimit import RateLimiter
from trading212_extractor.config import RAW_CSV_NAME, RunConfig, load_run_config
from trading212_extractor.export import raw_csv, wealthfolio
from trading212_extractor.extract.from_raw import histories_from_raw_csv
from trading212_extractor.extract.pipeline import extract_account
from trading212_extractor.model import AccountHistory, ParseError
from trading212_extractor.secrets_op import OpError, fetch_api_key
from trading212_extractor.symbology import TickerSymbolMapError, load_ticker_symbol_map

logger = logging.getLogger("trading212_extractor")


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="trading212-extract",
        description="Extract Trading212 transaction history into CSV.",
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    parser.add_argument(
        "--env-file",
        type=Path,
        default=Path(".env"),
        help="Path to a .env file with op:// secret references (default: %(default)s).",
    )
    parser.add_argument(
        "--env",
        choices=("live", "demo"),
        default=None,
        dest="environment",
        help="Trading212 API environment (overrides TRADING212_ENV).",
    )

    subparsers = parser.add_subparsers(dest="command", required=True)
    subparsers.add_parser("run", help="Pull all accounts' full history and write CSVs.")
    convert = subparsers.add_parser(
        "convert",
        help="Rebuild the Wealthfolio CSVs from an existing raw CSV (no network).",
    )
    convert.add_argument(
        "--input",
        type=Path,
        default=None,
        help="Raw transactions CSV to convert (default: <out>/%(default)s).",
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
    args = _build_parser().parse_args(argv)

    load_dotenv(dotenv_path=args.env_file if args.env_file.exists() else None)
    logger.info("trading212-extract %s", __version__)

    if args.command == "run":
        try:
            config = load_run_config(environment=args.environment)
        except Exception as exc:  # ConfigError
            logger.error("%s", exc)
            return 2
        try:
            return _run_extraction(config)
        except (TickerSymbolMapError, ParseError) as exc:
            logger.error("%s", exc)
            return 2
        except (AuthError, ApiError, OpError) as exc:
            logger.error("%s", exc)
            return 3

    if args.command == "convert":
        try:
            config = load_run_config(environment=args.environment, require_accounts=False)
        except Exception as exc:  # ConfigError (invalid environment)
            logger.error("%s", exc)
            return 2
        try:
            return _run_convert(config, args.input)
        except (TickerSymbolMapError, ParseError) as exc:
            logger.error("%s", exc)
            return 2

    return 2


def _write_outputs(config: RunConfig, histories: list[AccountHistory]) -> None:
    config.output_dir.mkdir(parents=True, exist_ok=True)
    raw_path = config.output_dir / RAW_CSV_NAME
    raw_rows = raw_csv.build_rows(histories)
    raw_csv.write_csv(raw_rows, raw_path)
    logger.info("wrote %s (%d rows)", raw_path, len(raw_rows))
    _write_wealthfolio(config, histories)


def _write_wealthfolio(config: RunConfig, histories: Iterable[AccountHistory]) -> None:
    symbols = load_ticker_symbol_map(config.ticker_symbol_map_path)
    export = wealthfolio.build_rows(histories, ticker_symbol_map=symbols)
    for path in wealthfolio.write_csv_per_account(export.rows, config.output_dir):
        logger.info("wrote %s", path)
    if export.unmapped:
        unique = sorted(set(export.unmapped))
        logger.warning("%d record(s) left out of Wealthfolio: %s", len(unique), unique)


def _run_extraction(config: RunConfig) -> int:
    histories: list[AccountHistory] = []
    for account in config.require_accounts():
        api_key = fetch_api_key(account.name, account.api_key_ref)
        limiter = RateLimiter(clock=time.monotonic, sleeper=time.sleep)
        with Trading212Client(config.base_url, api_key.key, rate_limiter=limiter) as client:
            histories.append(extract_account(client, account.name))

    _write_outputs(config, histories)
    return 0


def _run_convert(config: RunConfig, input_path: Path | None) -> int:
    source = input_path or (config.output_dir / RAW_CSV_NAME)
    if not source.exists():
        logger.error("raw CSV not found: %s (run `trading212-extract run` first)", source)
        return 2
    histories = histories_from_raw_csv(source)
    _write_wealthfolio(config, histories)
    logger.info("converted %s -> Wealthfolio CSV(s)", source)
    return 0


if __name__ == "__main__":
    sys.exit(main())
