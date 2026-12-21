---
description: "Use when modifying the dashboard UI under src/penroseparquetry/ui."
applyTo: 'src/penroseparquetry/ui/**/*.py'
---

# UI Conceptual Boundaries

The project includes a local loopback browser dashboard. Keep dependencies flowing in this direction:

`dashboard assets/server` -> `dashboard state/settings adapters` -> `core layout/generation`

Core generation modules must not depend on UI modules.

Cross-cutting error behavior must follow
[error-handling instructions](./error-handling.instructions.md).

## Package Boundaries

- Keep package-root modules limited to composition and server/bootstrap concerns.
- Keep route and HTTP orchestration in the dashboard server boundary.
- Keep settings conversion and layout snapshots in dashboard settings/state modules.
- Keep rendering and presentation formatting in presentation modules.
- Keep geometry algorithms and file-format contracts out of HTTP handlers and browser assets.

## Shared UI Infrastructure

- Keep shared settings conversion, preview coordination, and error presentation reusable.
- Keep file export path generation centralized; do not hand-build paths across server
  handlers or browser JavaScript.

## CSS Assets

- Prefer one shared stylesheet with scoped utility classes.
- Load shared CSS from the composition root.
- Do not encode application behavior in CSS or other static assets.

## State and Side Effects

- Keep interaction state limited to preview requests, form values, loading state,
  view selection, and obsolete-response handling.
- Keep filesystem/network/provider orchestration behind core services/adapters.

## Media Route Safety Rules

Two patterns are approved:

1. **App-controlled routes/helpers** for generated SVG export/download.
2. **Centralized media/path resolvers** for all UI links.

Prohibited patterns:

- Direct `file://` links or exposing local filesystem paths.
- Manual URL construction from raw path strings in pages/components.
- User-facing payloads containing local absolute paths.

## Contract Alignment

- Treat current project docs (`README.md` and `docs/`) as the active baseline.
- If UI behavior changes output semantics or user-facing terms, update docs in the same change.
