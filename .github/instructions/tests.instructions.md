---
description: Authoring rules for the test suite, including markers, async discipline, and guard-test design.
applyTo: 'tests/**/*.py'
---

# Tests

The test suite should prioritize correctness of geometry, SVG contracts, and CLI/config behavior.

## Write the Failing Test First

For behavior fixes, write or update tests before the code fix and confirm failure for the expected reason.

## Runner Configuration

Use repository-standard runners from `uv` (for example `uv run pytest` once tests are present).

## Markers and Layout

- Keep pure geometry tests separate from CLI/integration tests.
- Avoid network-dependent tests by default.

## Fixtures and Isolation

Use temporary directories (`tmp_path`) for generated SVGs and intermediate files.

## Assertion Strength

Assert on the domain effect, not on the fact that code ran.

- Prefer assertions on measurable geometry/output properties:
  - expected tile count ranges for fixed seeds/configs,
  - valid polygons,
  - expected output files and non-empty SVG payloads.
- Include negative-path tests for invalid dimensions, invalid colors, and unsupported options.

## Redundancy

Avoid duplicate tests that assert identical behavior at multiple layers without adding signal.

## Contract Sync Rule

When tests define or revise behavior contracts, update relevant docs/instructions in the same change.
