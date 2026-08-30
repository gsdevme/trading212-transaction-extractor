"""Resolve secrets from 1Password via the `op` CLI.

Trading212 API keys are configured as 1Password **secret references** using the
`op://<vault>/<item>/<field>` notation (typically supplied through a `.env`
file), so the vault/item/field are fully configurable without code changes.

`op` prompts for authorization (e.g. Touch ID) on each invocation. Secrets are
only ever held in memory and are never logged or written to disk.
"""

from __future__ import annotations

import subprocess
from collections.abc import Callable
from dataclasses import dataclass

Runner = Callable[[list[str]], str]
"""Runs a command and returns its stdout, raising on failure."""


class OpError(RuntimeError):
    """Raised when a secret cannot be resolved from 1Password."""


@dataclass(frozen=True, slots=True, repr=False)
class ApiKey:
    """A resolved Trading212 API key, labelled by account name.

    The key material is redacted from ``repr`` so it never leaks via logs or
    tracebacks.
    """

    account: str
    key: str

    def __repr__(self) -> str:
        return f"ApiKey(account={self.account!r}, key=<redacted>)"


def _default_runner(cmd: list[str]) -> str:
    result = subprocess.run(cmd, capture_output=True, text=True, check=True)
    return result.stdout


def resolve_secret(reference: str, *, runner: Runner = _default_runner) -> str:
    """Resolve a single `op://vault/item/field` secret reference to its value."""
    if not reference.startswith("op://"):
        raise OpError(
            f"secret reference must use op:// notation, got: {reference!r}",
        )
    try:
        raw = runner(["op", "read", reference])
    except Exception as exc:  # normalise any runner failure into OpError
        raise OpError(f"failed to read secret {reference!r} from 1Password: {exc}") from exc

    value = raw.strip()
    if not value:
        raise OpError(f"secret {reference!r} resolved to an empty value")
    return value


def fetch_api_key(account: str, reference: str, *, runner: Runner = _default_runner) -> ApiKey:
    """Resolve one account's API key from its `op://` secret reference."""
    return ApiKey(account=account, key=resolve_secret(reference, runner=runner))
