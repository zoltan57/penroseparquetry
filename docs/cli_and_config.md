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
- `ngen` >= 0: a minimum for P3; P1 chooses its own generation count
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

P1 starts with a centered star (`star`) or pentagon (`sun`) and uses labelled
P1 decomposition. It automatically chooses the number of φ² decomposition steps
needed to cover a disk around the bleed zone; the reported `ngen` is that count.
The output contains whole tiles, including those crossing the bleed boundary.

P1 rounds coordinates to a grid of `1e-9` times the tile edge. It checks disk
coverage with an area tolerance of `1e-8` times the squared edge, and overlap
with the larger of that tolerance and `1e-10` times the patch area. It fails
explicitly if coverage would require more than 20,000 tiles. The disk is
conservative and can require substantially more tiles than an elongated shape.
P1 remains experimental; inspect layouts before fabrication.

## Error behavior

- Invalid dimensions, border parameters, or unsupported tiling paths fail fast.
- User-facing CLI errors should remain concise and actionable.
