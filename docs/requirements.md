# Requirements

These are project goals, not a claim that every requirement is already met.
In particular, the current experimental P1 generator can leave gaps.

## Functional requirements

1. Generate parquetry layouts for:
   - circle
   - oval
   - rectangle
2. Support configurable border bands (0-3 bands), including color and thickness.
3. Generate Penrose tiling inside the inner field.
4. Support at least P3 and P1 tiling families.
5. Support bleed/overlap margin beyond the inner field for trimming workflows.
6. Emit three SVG artifacts per run:
   - `<prefix>_borders_and_cnc.svg`
   - `<prefix>_tiles_bleed.svg`
   - `<prefix>_combined_preview.svg`
7. Support mm/in units and unit-appropriate defaults for minimum tile edge.
8. Support tile color customization, snapped to web-safe colors.

## Non-functional requirements

1. Deterministic output for the same config/CLI inputs.
2. Input validation with actionable error messages.
3. Core geometry logic remains separate from CLI and future UI layers.
4. Output files must be non-empty and valid SVG documents.
