---
description: Require docs updates when code changes user-visible behavior or project contracts.
applyTo: 'src/penroseparquetry/**/*.py'
---

# Documentation Sync Requirements

This repository is currently geometry/CLI focused. Keep documentation lightweight but accurate.

## Update documentation in the same change when any of these change

1. **CLI/config contract**
   - Command-line flags, config keys in `parquetry.cfg`, defaults, accepted values, and units.
   - **Required update target:** `README.md` and/or a contract doc under `docs/`.

2. **Geometry/output contract**
   - Supported shape kinds, tiling-family behavior, bleed/border semantics, or generated SVG outputs.
   - **Required update target:** `README.md` and/or a contract doc under `docs/`.

3. **Error/validation behavior**
   - Input validation rules and user-facing failures.
   - **Required update target:** `README.md` and/or a contract doc under `docs/`.

4. **Scope decisions**
   - Supported vs deferred features (for example P2 status, planned UI scope).
   - **Required update target:** project scope docs (`README.md`, `docs/requirements.md`,
     and `docs/architecture.md`).

## Working rule

If behavior or contracts changed, docs must be updated in the same PR.
If only refactoring/internal structure changed with no contract impact, docs are optional.
