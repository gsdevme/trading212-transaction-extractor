# Project Specifications

## Authority

These documents specify the Trading212 Transaction Extractor as it is currently supported.
Specifications, tests, and source code are complementary evidence. A conflict is drift that must
be reported and explicitly resolved; no artifact silently overrides another.

## Specifications

1. [System architecture](01-system-architecture.md)
2. [Authentication and configuration](02-authentication-and-configuration.md)
3. [Extraction and domain model](03-extraction-and-domain-model.md)
4. [CSV exports](04-csv-exports.md)
5. [CLI and configuration](05-cli-and-configuration.md)
6. [Quality and security](06-quality-and-security.md)

## Evidence convention

Each specification names the relevant source and tests as evidence. Evidence links intentionally
avoid private runtime data and do not duplicate implementation line by line.

## Maintenance

Read the relevant specs before changing behavior. Propose and obtain approval for contract changes
before implementation. After implementation, reconcile the relevant specs, tests, and source.
Historical material under `docs/superpowers/` is context, not a current specification.
