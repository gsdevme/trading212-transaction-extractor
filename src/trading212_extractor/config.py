"""Static configuration and runtime paths.

Trading212 API keys are configured via environment variables (typically loaded
from a `.env` file) holding 1Password `op://vault/item/field` secret references.
Each key belongs to exactly one account, discovered by a shared env-var prefix:

    TRADING212_OP_API_KEY_<ACCOUNT>=op://vault/item/field

The suffix after the prefix is the account name used in output filenames and the
CSV `account` column. Add an account by adding a line.
"""

from __future__ import annotations

import os
from collections.abc import Mapping
from dataclasses import dataclass, field
from pathlib import Path

# Environment prefix for per-account API-key secret references (op:// notation).
ENV_API_KEY_PREFIX = "TRADING212_OP_API_KEY_"
# Environment variable selecting the API environment (live | demo).
ENV_ENVIRONMENT = "TRADING212_ENV"

# API base URLs, selected by environment.
BASE_URLS = {
    "live": "https://live.trading212.com",
    "demo": "https://demo.trading212.com",
}
DEFAULT_ENVIRONMENT = "live"

# Repo-root-relative output directory. Gitignored: it holds real account data.
PROJECT_ROOT = Path(__file__).resolve().parents[2]
OUTPUT_DIR = PROJECT_ROOT / "out"
RAW_CSV_NAME = "trading212_transactions.csv"
TICKER_SYMBOL_MAP_PATH = Path("ticker-symbol-map.json")


class ConfigError(RuntimeError):
    """Raised when required configuration is missing or invalid."""


@dataclass(frozen=True, slots=True)
class AccountConfig:
    """One account's name and 1Password API-key reference."""

    name: str
    api_key_ref: str  # op:// secret reference


@dataclass(frozen=True, slots=True)
class RunConfig:
    """Options for a single extraction run."""

    accounts: tuple[AccountConfig, ...] = ()
    environment: str = DEFAULT_ENVIRONMENT
    output_dir: Path = field(default=OUTPUT_DIR)
    ticker_symbol_map_path: Path = field(default=TICKER_SYMBOL_MAP_PATH)

    @property
    def base_url(self) -> str:
        return BASE_URLS[self.environment]

    def require_accounts(self) -> tuple[AccountConfig, ...]:
        """Return the configured accounts, raising if none are configured."""
        if not self.accounts:
            raise ConfigError(
                "no accounts configured; set at least one "
                f"{ENV_API_KEY_PREFIX}<ACCOUNT> op:// reference in .env "
                "(see .env.example)"
            )
        return self.accounts


def _discover_accounts(source: Mapping[str, str]) -> tuple[AccountConfig, ...]:
    accounts: list[AccountConfig] = []
    for name, value in source.items():
        if not name.startswith(ENV_API_KEY_PREFIX):
            continue
        account = name[len(ENV_API_KEY_PREFIX) :].strip()
        reference = value.strip()
        if account and reference:
            accounts.append(AccountConfig(name=account, api_key_ref=reference))
    accounts.sort(key=lambda a: a.name)
    return tuple(accounts)


def _resolve_environment(source: Mapping[str, str], override: str | None) -> str:
    raw = (override or source.get(ENV_ENVIRONMENT) or DEFAULT_ENVIRONMENT).strip().lower()
    if raw not in BASE_URLS:
        raise ConfigError(f"invalid {ENV_ENVIRONMENT}={raw!r}; expected one of {sorted(BASE_URLS)}")
    return raw


def load_run_config(
    *,
    env: Mapping[str, str] | None = None,
    environment: str | None = None,
    require_accounts: bool = True,
) -> RunConfig:
    """Build a `RunConfig` from the environment.

    Args:
        environment: overrides ``TRADING212_ENV`` when given (from ``--env``).
        require_accounts: when True, raise if no account key references exist.

    Raises:
        ConfigError: if ``require_accounts`` and no accounts are configured, or
            if the resolved environment is invalid.
    """
    source: Mapping[str, str] = os.environ if env is None else env
    accounts = _discover_accounts(source)
    resolved_env = _resolve_environment(source, environment)

    if require_accounts and not accounts:
        raise ConfigError(
            "no accounts configured; set at least one "
            f"{ENV_API_KEY_PREFIX}<ACCOUNT> op:// reference in .env (see .env.example)"
        )

    return RunConfig(accounts=accounts, environment=resolved_env)
