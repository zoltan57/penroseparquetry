# Architecture

## Runtime shape

Current runtime is CLI-first:

1. `penroseparquetry.cli` (and root wrapper `run_parquetry.py`) reads config + CLI overrides.
2. `LayoutSpec` is assembled as the typed input contract.
3. `build_layout` generates geometry and tiled pieces.
4. SVG writer functions produce output artifacts.

## Module responsibilities

- `src/penroseparquetry/layout.py`
  - core layout data models (`LayoutSpec`, `LayoutResult`, `TilePiece`)
  - shape and border construction
  - tile generation orchestration (P3/P1)
  - SVG writing
- `src/penroseparquetry/penrose.py`
  - P3 Robinson-triangle deflation engine and tiling mechanics
- `src/penroseparquetry/p1_tiling.py`
  - P1 tile patch generation by segment length and matching rules
- `src/penroseparquetry/cli.py`
  - user-facing CLI boundary and config handling
- root compatibility wrappers (`parquetry.py`, `penrose.py`, `p1_tiling.py`, `run_parquetry.py`)
  - preserve existing root script/import usage while canonical implementation lives under `src/penroseparquetry`

## Boundary rules

1. Core geometry modules must not depend on UI frameworks.
2. CLI/module boundary handles user input normalization and error display.
3. Future UI should call core layout/generation APIs rather than duplicating algorithms.

## Future UI direction

Planned UI should layer on top of existing core contracts:

- collect and validate user inputs
- call `LayoutSpec` + `build_layout`
- expose generated SVG artifacts and summaries
