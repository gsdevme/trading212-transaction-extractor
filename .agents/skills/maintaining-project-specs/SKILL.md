---
name: maintaining-project-specs
description: >-
  Use when changing, reviewing, or auditing behavior, data contracts, security boundaries, CLI
  interfaces, or documented architecture in this repository.
---

# Maintaining Project Specs

## Core principle

`docs/specs/`, tests, and source must agree. A mismatch is a decision point, not permission to
silently rewrite whichever artifact looks stale.

## Before behavior-changing work

1. Read `docs/specs/README.md` and the relevant numbered specs.
2. Compare the requested behavior with explicit current claims.
3. If the contract would change or is unspecified, present the proposed spec change and obtain
   explicit approval before writing tests or implementation.
4. Use the approved spec as the target for tests and code.

Supplied change details define a proposal; they do not replace approval for a changed contract.
Purely internal changes do not require spec edits unless they cross an explicit architectural
boundary or alter observable behavior.

## Reconciliation

Inspect only the relevant specs, source, and meaningful tests. Return:

- Verdict: aligned or drift detected.
- Scope: artifacts examined.
- Findings: each claim paired with exact evidence.
- Classification: contradiction, undocumented behavior, obsolete requirement, missing test
  evidence, or aligned behavior.
- Resolution options: change the spec, change implementation/tests, or clarify intent.
- Approval gate: confirm no mutation occurred and request approval before applying a resolution.

Reconciliation is read-only, including for an obvious or narrowly scoped mismatch, unless the user
separately approves a resolution. An approved behavior change is incomplete until relevant specs,
tests, and source agree.
