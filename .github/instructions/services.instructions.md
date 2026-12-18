---
description: Follow these guidelines when editing the services
applyTo: 'src/penroseparquetry/**/*.py'
---

# Core Module Boundaries

This project currently centers on geometric tiling generation and SVG output.

## Structure rules

- Keep pure geometry logic independent from CLI/file output concerns.
- Core generation code must be deterministic for the same inputs.
- Put parsing/argument/config handling at edges (CLI runners), not in geometry primitives.
- Favor typed dataclasses for input/output contracts.

## Dependency rules

- Core modules must not depend on UI frameworks.
- If a future UI is introduced, UI code should call core services/functions and not reimplement geometry.
- If provider integrations are added later, keep adapter code isolated from core generation logic.

## Error behavior

- Validate inputs at module boundaries.
- Raise explicit exceptions with clear, actionable messages.
- Preserve cause chains (`raise ... from ...`) when translating exceptions.

## Output contract discipline

- Keep SVG-writing behavior explicit and testable.
- Avoid hidden mutation and global state in generation code.
- If output shape/file semantics change, update docs and smoke tests in the same change.
