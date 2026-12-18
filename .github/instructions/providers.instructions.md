---
description: Rules for external adapters (optional/future) such as remote tiling, assets, or AI helpers.
applyTo: 'src/penroseparquetry/providers/**/*.py'
---

# Provider Adapters (Optional/Future)

Use this guidance only if provider-style integrations are added under `src/penroseparquetry/providers/`.

## Layer boundary

- Provider-specific details stay in adapters.
- Core geometry and layout modules must not depend on provider SDK types.
- Adapters should return typed project models, not raw unvalidated dict payloads.

## Reliability and safety

- Reuse clients when supported by the SDK.
- Apply explicit timeouts.
- Never log credentials, auth headers, or secrets.
- Raise explicit adapter exceptions and preserve cause chains.

## Contract discipline

- Validate provider responses with typed schemas.
- Keep provider model names/endpoints centralized and configurable.
- If provider behavior changes user-visible output, update `README.md` and tests in the same change.
