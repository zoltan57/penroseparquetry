# CLI and Configuration Contract

## CLI entrypoint

- Package entrypoint: `penroseparquetry`
- Config file: `parquetry.cfg` (default when present)
- CLI arguments override config values.

The former root-level `run_parquetry.py` script has been removed. After
installing the project, run `uv run penroseparquetry` instead.

## Key input contract

- `shape`: `circle` | `oval` | `rectangle`
- `tiling-family`: `P3` | `P2` | `P1` (P3 and experimental P1 are available; P2 is not implemented)
- `units`: `mm` | `in`
- `width` > 0
- `height` > 0 (defaults to width when omitted)
- `bleed` >= 0
- `ngen` >= 0
- optional explicit tile edge / segment length
- up to 3 border entries

## Output contract

Each successful run writes:

1. `<prefix>_borders_and_cnc.svg`
2. `<prefix>_tiles_bleed.svg`
3. `<prefix>_combined_preview.svg`

and prints a summary including:

- family
- resolved edge length
- generation/layer count
- interior/overlap tile counts

P1 can leave gaps in the field. A successful command does not guarantee complete
coverage or establish that a layout follows P1 deflation rules.

## Error behavior

- Invalid dimensions, border parameters, or unsupported tiling paths fail fast.
- User-facing CLI errors should remain concise and actionable.
