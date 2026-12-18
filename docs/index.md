# Penrose Parquetry Documentation

This directory is the active project documentation baseline for `penroseparquetry`.

## Reading order

1. [Requirements](requirements.md)
2. [Architecture](architecture.md)
3. [CLI and Configuration Contract](cli_and_config.md)
4. [Design Intent and References](design_intent_and_references.md)
5. [Proposed Pattern Generator Contract](pattern_generator_contract.md)

## Current scope

- Python-based Penrose parquetry generator.
- Shape coverage for circle, oval, and rectangle.
- P3 and experimental P1 generation are available; P1 checks coverage and overlap.
- SVG output pipeline for:
  - borders + CNC outline
  - tiles + bleed
  - combined preview

## Planned scope

UI development is planned. Until then, CLI and core geometry modules are the source of runtime behavior.
