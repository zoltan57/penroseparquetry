---
description: "Use when modifying future UI code under src/penroseparquetry/ui."
applyTo: 'src/penroseparquetry/ui/**/*.py'
---

# UI Conceptual Boundaries

This project does not yet include a full UI. When UI code is added, keep dependencies flowing in this direction:

`ui/app root` -> `pages/controllers` -> `components` -> `core generation`

Core generation modules must not depend on UI modules.

Cross-cutting error behavior must follow
[error-handling instructions](./error-handling.instructions.md).

## Package Root

- Keep the UI package root as composition/bootstrap only.
- Do not put feature rendering or geometry business logic in the package root.

## Pages

- Pages own route registration and route-level orchestration.
- Resolve input, call core generation APIs, and coordinate navigation/notifications here.
- Keep geometry algorithms and file-format contracts out of page callback code.

## Components

- Components own reusable rendering, widget-local state, input normalization, and presentation-only formatting.
- Expose user actions through typed callbacks.
- Do not call persistence/providers directly from components.
- A component may compose lower-level components, but it must not import from `pages`.

## Shared UI Infrastructure

- Keep shared layout/navigation and error presentation in reusable component modules.
- Keep file export path generation centralized; do not hand-build paths across page/component code.

## CSS Assets

- Prefer one shared stylesheet with scoped utility classes.
- Load shared CSS from the composition root.
- Do not encode application behavior in CSS or other static assets.

## State and Side Effects

- Limit component state to ephemeral interaction state such as loading flags, form values, dialogs, and expansion state.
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

- Treat current project docs (`README.md` and future `docs/`) as the active baseline.
- If UI behavior changes output semantics or user-facing terms, update docs in the same change.
