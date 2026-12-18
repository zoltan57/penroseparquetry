# Penrose Parquetry Documentation

This directory is the active project documentation baseline for `penroseparquetry`.

## Reading order

1. [Requirements](requirements.md)
2. [Architecture](architecture.md)
3. [CLI and Configuration Contract](cli_and_config.md)
4. [Design Intent and References](design_intent_and_references.md)

## Current scope

- Python-based Penrose parquetry generator.
- Shape coverage for circle, oval, and rectangle.
- Tiling families currently implemented: P3 and P1.
- SVG output pipeline for:
  - borders + CNC outline
  - tiles + bleed
  - combined preview

## Planned scope

UI development is planned. Until then, CLI and core geometry modules are the source of runtime behavior.
