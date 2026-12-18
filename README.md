# Penrose Parquetry

Generate Penrose-based parquetry veneer layout SVGs for furniture shapes.

## What this project does

- Builds layouts for `circle`, `oval`, and `rectangle` shapes.
- Supports Penrose tiling families:
  - **P3** (thick/thin rhombs)
  - **P1** (pentagons, stars, boats, diamonds)
- Produces three SVG artifacts per run:
  - borders + CNC outline
  - tiles + bleed
  - combined preview

**P1 is experimental:** the current placement algorithm can leave gaps and does
not implement P1 deflation. Inspect generated layouts before using them for fabrication.

## Quickstart

### 1) Install dependencies

```bash
uv sync --locked
```

### 2) Run with config defaults

```bash
uv run penroseparquetry
```

This uses [parquetry.cfg](./parquetry.cfg) when present.
### 3) Run with CLI overrides

```bash
uv run penroseparquetry --shape rectangle --width 406.4 --height 406.4 --units mm --tiling-family P1 --p1-segment-length 25 --out-dir images --prefix layout
```

## Outputs

Each successful run writes:

1. `<prefix>_borders_and_cnc.svg`
2. `<prefix>_tiles_bleed.svg`
3. `<prefix>_combined_preview.svg`

## Documentation

- Docs index: [docs/index.md](./docs/index.md)
- Requirements: [docs/requirements.md](./docs/requirements.md)
- Architecture: [docs/architecture.md](./docs/architecture.md)
- CLI + config contract: [docs/cli_and_config.md](./docs/cli_and_config.md)
- Design intent + references: [docs/design_intent_and_references.md](./docs/design_intent_and_references.md)

## Notes

- The former root-level compatibility modules and `run_parquetry.py` have been
  removed. Import from `penroseparquetry` or its modules and use the package
  entrypoint shown above.
- `P2` is listed as a planned family but is not yet implemented.
- UI development is planned; current runtime is CLI-first.