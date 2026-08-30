# Authentication and Configuration

## API keys and 1Password

Trading212 API keys are configured as 1Password **secret references** in `op://<vault>/<item>/<field>`
notation, supplied through environment variables (typically a `.env` file). Only references are
stored; the `op` CLI resolves them at runtime and prompts for authorization (e.g. Touch ID) on each
invocation. Resolved keys are held only in memory and are redacted from `repr`, so they never leak
through logs or tracebacks.

The resolver is exercised through an injectable `runner` seam so tests never invoke the real `op`
binary. A non-`op://` reference, an empty resolved value, or a runner failure raises `OpError`.

## Multiple accounts

One Trading212 API key authenticates exactly one account. Accounts are discovered from environment
variables sharing the prefix `TRADING212_OP_API_KEY_`; the suffix after the prefix is the account
name used in output filenames and the CSV `account` column:

```text
TRADING212_OP_API_KEY_ISA=op://Private/Trading212 ISA/credential
TRADING212_OP_API_KEY_INVEST=op://Private/Trading212 Invest/credential
```

Adding an account is adding a line. Discovered accounts are sorted by name. Entries with a blank
name or blank reference are ignored.

## Authentication scheme

Requests use the legacy raw-key scheme: the resolved API key is sent verbatim in the `Authorization`
header, with no `Bearer` or `Basic` prefix. (The API also supports HTTP Basic with a key/secret
pair; this project deliberately uses the still-supported raw-key scheme to keep one secret per
account.) A `401` or `403` response raises `AuthError`.

## API environment

The `TRADING212_ENV` variable (or the `--env` flag, which overrides it) selects the API environment:
`live` (`https://live.trading212.com`, the default) or `demo` (`https://demo.trading212.com`). Any
other value raises `ConfigError`.

## Security

`.env` and `out/` are gitignored. Environment configuration contains only `op://` references, test
fixtures are redacted, and generated CSVs must be reviewed before sharing. The tool is for personal
use against the user's own accounts only.

## Evidence

- [1Password resolver](../../src/trading212_extractor/secrets_op.py)
- [Configuration and account discovery](../../src/trading212_extractor/config.py)
- [Raw-key HTTP client](../../src/trading212_extractor/api/client.py)
- [Environment template](../../.env.example)
- [Secret-resolution tests](../../tests/test_secrets_op.py)
- [Configuration tests](../../tests/test_config.py)
- [Client auth-header tests](../../tests/test_client.py)
