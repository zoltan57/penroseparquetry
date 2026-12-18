---
description: Cross-cutting error handling rules for geometry generation, CLI, and future UI.
applyTo: 'src/penroseparquetry/**/*.py'
---

# Error Handling (Cross-cutting)

Use explicit, user-safe errors for geometry generation and CLI flows.

## Categories

Use these categories consistently in messages and logs:

- `validation`: invalid user input or config values.
- `processing`: geometry generation/serialization failure.
- `internal`: unexpected bug.

## Boundaries

- **Core geometry/service code:** raise typed exceptions (`ValueError` or project-specific custom types).
- **CLI entry points:** convert internal exceptions to concise user messages and non-zero exits.
- **Future UI/API:** show user-safe messages; keep raw diagnostics in logs only.

## Guardrails

- Do not swallow exceptions silently.
- Preserve causal chains with `raise ... from exc`.
- No success-shaped fallback returns after failures.
- Never expose local absolute filesystem paths or secrets in user-facing messages.

## Retry guidance

No automatic retries for validation failures.
Processing retries are allowed only when deterministic and safe (for example transient I/O), and must be explicit.
