# Requirements

These are project goals, not a claim that every requirement is already met.

## Functional requirements

1. Generate parquetry layouts for:
   - circle
   - oval
   - rectangle
2. Support configurable border bands (0-3 bands), including color and thickness.
3. Generate Penrose tiling inside the inner field.
4. Support P1, P2, and P3 tiling families.
5. Support bleed/overlap margin beyond the inner field for trimming workflows.
6. Emit three SVG artifacts and a preset when saving SVGs:
   - `<id>_borders.svg`
   - `<id>_tiles_bleed.svg`
   - `<id>_combined_preview.svg`
   - `<id>.cfg`
7. Support mm/in units and a configurable minimum tile edge in the selected units.
8. Support full six-digit RGB color customization without web-safe quantization,
   plus dashboard color-scheme generation and individual color editing.
9. Support optional 300 DPI PNG export of the combined dashboard preview.

## Non-functional requirements

1. Deterministic output for the same config/CLI inputs.
   Fixed settings must generate equivalent geometry and byte-identical repeated
   SVG payloads for the same rendering inputs.
2. Input validation with actionable error messages.
3. Core geometry logic remains separate from CLI and UI layers.
4. Output files must be non-empty and valid SVG documents.
