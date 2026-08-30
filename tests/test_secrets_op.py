"""Tests for the 1Password (`op`) secret-reference resolver.

These never invoke the real `op` binary: a fake runner returns canned output.
"""

from __future__ import annotations

import pytest

from trading212_extractor.secrets_op import ApiKey, OpError, fetch_api_key, resolve_secret


def test_resolve_secret_calls_op_read_and_strips() -> None:
    seen: list[list[str]] = []

    def runner(cmd: list[str]) -> str:
        seen.append(cmd)
        return "t212-key\n"

    value = resolve_secret("op://Private/Trading212/credential", runner=runner)

    assert value == "t212-key"
    assert seen == [["op", "read", "op://Private/Trading212/credential"]]


def test_resolve_secret_rejects_non_op_reference() -> None:
    with pytest.raises(OpError, match="op:// notation"):
        resolve_secret("Private/Trading212/credential", runner=lambda cmd: "x")


def test_resolve_secret_rejects_empty_value() -> None:
    with pytest.raises(OpError, match="empty value"):
        resolve_secret("op://Private/Trading212/credential", runner=lambda cmd: "  \n")


def test_resolve_secret_wraps_runner_failure() -> None:
    def runner(cmd: list[str]) -> str:
        raise RuntimeError("op not signed in")

    with pytest.raises(OpError, match="op not signed in"):
        resolve_secret("op://Private/Trading212/credential", runner=runner)


def test_fetch_api_key_resolves_and_labels_account() -> None:
    key = fetch_api_key(
        "ISA",
        "op://Private/Trading212 ISA/credential",
        runner=lambda cmd: "secret-key",
    )

    assert key == ApiKey(account="ISA", key="secret-key")


def test_repr_does_not_leak_key() -> None:
    key = ApiKey(account="ISA", key="super-secret-key")

    text = repr(key)

    assert "super-secret-key" not in text
    assert "ISA" in text
