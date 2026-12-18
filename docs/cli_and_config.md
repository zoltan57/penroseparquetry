# CLI and Configuration Contract

## CLI entrypoint

- Package entrypoint: `penroseparquetry`
- Config file: `parquetry.cfg` (default when present)
- CLI arguments override config values.

The former root-level `run_parquetry.py` script has been removed. After
installing the project, run `uv run penroseparquetry` instead.

## Key input contract

- `shape`: `circle` | `oval` | `rectangle`
- `tiling-family`: `P3` | `P2` | `P1` (P1 and P2 are experimental)
- `units`: `mm` | `in`
- `width` > 0
- `height` > 0 (defaults to width when omitted)
- `bleed` >= 0
- `ngen` >= 0: requested decomposition generations; fewer are used if the
  minimum edge has already been reached
- `min_tile_edge` > 0: minimum physical tile edge, set with `--min-edge`
- up to 3 border entries

`ngen` controls tile density for all three families. Once the minimum edge is
reached, increasing `ngen` does not further refine the layout. P1 uses φ²
decomposition steps, P2 uses φ steps, and P3 uses its own deflation steps.
For P2, the reported edge is the shorter side of each kite or dart; its longer
side is φ times that length. The summary reports the actual edge and generation
count. Height defaults to width when omitted, so an oval requires unequal width
and height to appear non-circular.

The former `tile_edge`, P1 `segment_length`, `scale_with_shape`, and
`shape_edge_divisor` config settings and their CLI flags have been removed.
Remove them from existing configs and set `ngen` and `min_tile_edge` instead;
nonblank legacy settings are rejected rather than ignored.

## Output contract

The default prefix is the shape immediately followed by the width, such as
`oval406.4`. An explicit `--prefix` or nonblank config `prefix` overrides it.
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
P1 decomposition. It scales the patch to cover a disk around the bleed zone,
using the farthest point on its boundary to determine the radius. It respects
the requested generation count and minimum edge. The output contains whole
tiles, including those crossing the bleed boundary.

P1 rounds coordinates to a grid of `1e-9` times the tile edge. It checks disk
coverage with an area tolerance of `1e-8` times the squared edge, and overlap
with the larger of that tolerance and `1e-10` times the patch area. It fails
explicitly if the requested generations would require more than 20,000 tiles. The disk is
conservative and can require substantially more tiles than an elongated shape.
P1 remains experimental; inspect layouts before fabrication.

P2 begins with five kites (`sun`) or five darts (`star`) around the center.
Its triangle-based decomposition completes boundary halves to produce whole
kites and darts; the center motif can change with decomposition. P2 uses the
same conservative bleed-zone disk as P1. Its coordinates are rounded to a grid
of `1e-9` times the shorter tile edge; candidate tiles are deduplicated at
`1e-7` of that edge. Coverage and overlap use the same area tolerances as P1,
and generation stops with an explicit error above 20,000 tiles. Set
`kite_color` and `dart_color` in the `[p2]` config section. P2 is experimental;
inspect layouts before fabrication.

The existing P3 implementation is limited to nine generations; requests that
would need more before reaching the minimum edge fail explicitly.

## Error behavior

- Invalid dimensions, border parameters, or unsupported tiling paths fail fast.
- User-facing CLI errors should remain concise and actionable.
