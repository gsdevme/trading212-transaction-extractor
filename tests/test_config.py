"""Tests for run configuration loading from the environment."""

from __future__ import annotations

import pytest

from trading212_extractor.config import (
    AccountConfig,
    ConfigError,
    RunConfig,
    load_run_config,
)


def test_load_run_config_discovers_prefixed_accounts() -> None:
    env = {
        "TRADING212_OP_API_KEY_ISA": "op://Private/T212 ISA/credential",
        "TRADING212_OP_API_KEY_INVEST": "op://Private/T212 Invest/credential",
        "UNRELATED": "ignored",
    }

    config = load_run_config(env=env)

    assert config.accounts == (
        AccountConfig(name="INVEST", api_key_ref="op://Private/T212 Invest/credential"),
        AccountConfig(name="ISA", api_key_ref="op://Private/T212 ISA/credential"),
    )


def test_load_run_config_defaults_to_live_environment() -> None:
    env = {"TRADING212_OP_API_KEY_ISA": "op://v/i/c"}

    config = load_run_config(env=env)

    assert config.environment == "live"
    assert config.base_url == "https://live.trading212.com"


def test_load_run_config_reads_environment_from_env() -> None:
    env = {"TRADING212_OP_API_KEY_ISA": "op://v/i/c", "TRADING212_ENV": "demo"}

    config = load_run_config(env=env)

    assert config.environment == "demo"
    assert config.base_url == "https://demo.trading212.com"


def test_environment_override_wins_over_env_var() -> None:
    env = {"TRADING212_OP_API_KEY_ISA": "op://v/i/c", "TRADING212_ENV": "demo"}

    config = load_run_config(env=env, environment="live")

    assert config.environment == "live"


def test_invalid_environment_raises() -> None:
    env = {"TRADING212_OP_API_KEY_ISA": "op://v/i/c", "TRADING212_ENV": "staging"}

    with pytest.raises(ConfigError, match="invalid TRADING212_ENV"):
        load_run_config(env=env)


def test_no_accounts_raises_when_required() -> None:
    with pytest.raises(ConfigError, match="no accounts configured"):
        load_run_config(env={})


def test_no_accounts_allowed_when_not_required() -> None:
    config = load_run_config(env={}, require_accounts=False)

    assert config.accounts == ()


def test_blank_reference_is_skipped() -> None:
    env = {"TRADING212_OP_API_KEY_ISA": "   "}

    with pytest.raises(ConfigError, match="no accounts configured"):
        load_run_config(env=env)


def test_require_accounts_raises_when_unset() -> None:
    config = RunConfig()

    with pytest.raises(ConfigError, match="no accounts configured"):
        config.require_accounts()
