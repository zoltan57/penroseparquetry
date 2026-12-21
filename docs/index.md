# Penrose Parquetry Documentation

This directory is the active project documentation baseline for `penroseparquetry`.

## Reading order

1. [Requirements](requirements.md)
2. [Architecture](architecture.md)
3. [CLI and Configuration Contract](cli_and_config.md)
4. [Design Intent and References](design_intent_and_references.md)
5. [Proposed Pattern Generator Contract](pattern_generator_contract.md)

## Reviews

- Dated review reports are audit artifacts, not canonical contracts:
  - [2026-12-21 code review](reviews/2026-12-21-code-review.md)

## Current scope

- Python-based Penrose parquetry generator.
- Shape coverage for circle, oval, and rectangle.
- P1, P2, and P3 generation; each checks coverage and overlap.
- SVG output pipeline for:
  - borders
  - tiles + bleed
  - combined preview
- Local browser dashboard for editing settings, previewing, exporting presets, and saving designs.
