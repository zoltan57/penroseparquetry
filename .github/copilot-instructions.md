# Copilot Instructions — penroseparquetry

## Project Stack & Commands
- Python 3.12+, managed with `uv`.
- Install: `uv sync --locked`
- Run default: `uv run penroseparquetry`
- Run preset: `uv run penroseparquetry --preset presets/p1-rectangle-914x610-mm.cfg`
- Tests: `uv run pytest -q`

## Architecture & Module Boundaries
- **Configuration (Single Source of Truth):**
  - All Pydantic configuration models, validation rules, and typed defaults live exclusively in `settings.py`.
  - Do NOT create duplicate Pydantic models, ad-hoc config dicts, or parallel validation in other modules.
  - If `config.py` exists, it may only re-export from `settings.py` or hold pure preset-file I/O with zero validation logic. Never introduce circular imports.
  - `.cfg` preset files contain data only—never executable Python.
- **Shared Tiling Pipeline (P1, P2, P3 Parity):**
  All three families (`P1`, `P2`, `P3`) must flow through the same outer pipeline:
  1. Build the target `Shape` (circle, oval, rectangle) and dimensions in explicit units (e.g., `mm`).
  2. Generate a tile field covering `shape + bleed` via a common generator interface:
     - Internal sub-workflow: (a) create seed pattern, (b) expand via inflation/deflation for `ngen` generations OR until `min_edge_length` is reached, bounded by a hard `max_generations` cap.
     - Keep P1's pentagon/star/boat/diamond assembly isolated inside the P1 generator module; return normalized polygons `(vertices, tile_kind, color_role)` in shared coordinates.
  3. Optionally build the `border_layer` on a layer above the tile field.
  4. Write the three SVG layers to disk:
     - `<prefix>_borders.svg` (cutting SVG with trim guides)
     - `<prefix>_tiles_bleed.svg` (cutting SVG with bleed and trim guides)
     - `<prefix>_combined_preview.svg` (finished visualization)

## Coding Guardrails (Anti-Bloat)
- Prefer pure functions and plain dataclasses/Pydantic models over abstract base classes, registries, or plugin frameworks.
- Inline single-use helper functions; do not add speculative "future direction" hooks or backwards-compatibility shims.
- Do not modify unrelated modules or reformat untouched code.

## Testing Rules
- Write concise `pytest` tests covering **user-visible contracts and geometric invariants only**:
  - Config validation (valid presets parse; invalid dimensions, negative bleed, or invalid `min_edge_length` raise clear errors).
  - P1/P2/P3 parity (same layer names, shared coordinate origin, non-empty polygons covering `shape + bleed`).
  - Termination & tolerances (`ngen=0`, `min_edge_length` early-stop, `max_generations` cap, no zero-length segments).
  - SVG export smoke checks (all three files created, valid non-empty XML).
  - Do NOT write tests that mirror private helpers, re-test Pydantic defaults or stdlib/third-party math, mock internal modules, or assert fragile full SVG strings.
  - Do not expand dashboard UI features in V1; keep existing `penroseparquetry-ui` smoke tests intact.
