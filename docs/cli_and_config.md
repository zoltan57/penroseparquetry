# CLI and Configuration Contract

## CLI entrypoint

- Package entrypoint: `penroseparquetry`
- Explicit CLI flags override defaults in `config.py`.
- The CLI does not load environment variables or preset files implicitly.
- The dashboard lists `.cfg` presets in its selected output folder and loads
  one when requested. Loading preserves the selected output folder.
- `resolve_settings()` and `load_preset()` in `src/penroseparquetry/settings.py`
  support explicit preset paths for Python callers.

## Key input contract

- `shape`: `circle` | `oval` | `rectangle`
- `tiling-family`: `P3` | `P2` | `P1`
- `p3_sun_highlight`: `true` | `false` (optional deterministic split of P3
  thick-rhomb suns into two selectable color classes)
- `edge_profile`: `straight` | `parabolic` | `spike` | `spikes-and-arcs` | `puzzle`
  (default `straight`)
- `parabolic_intensity`: -225 to 225 percent (default 100), used by the shared
  parabolic profile
- `parabolic_apex`: 25–75 percent of the chord (default 40), used by the
  shared parabolic profile
- `units`: `mm` | `in`
- `width` must be finite and > 0
- `height` must be finite and > 0 (defaults to width when omitted)
- `bleed` must be finite and >= 0
- `ngen` >= 0: requested decomposition generations; fewer are used if the
  minimum edge has already been reached
- `min_tile_edge` >= 0: minimum physical tile edge, set with `--min-edge`.
  The built-in default is 25.4 in the selected units; a blank dashboard field
  also uses that default. Zero disables the floor. The Python API helper uses
  zero when the minimum is omitted; direct `LayoutSpec` callers must supply it.
- up to 3 border entries, each with a finite, non-negative thickness

`DEFAULT_BORDERS` in `config.py` sets the default outer-to-inner border set as
`(thickness, color)` pairs. Thicknesses use `DEFAULT_UNITS`; with the default
millimetre units, the built-in set is 25.4 mm and 6.35 mm. Use `--no-borders`
to disable the configured borders for a CLI run.

Colors are six-digit hexadecimal RGB values, with or without a leading `#`.
They are validated and preserved in SVG output; they are not snapped to a
web-safe palette. The dashboard provides named palettes grouped into earth
tones, pastels, muted neutrals, coastal, botanical, and jewel tones. Applying
a palette assigns its swatches across tile, differentiation, and border colors,
which remain individually editable.

`ngen` controls tile density for all three families. Once the minimum edge is
reached, increasing `ngen` does not further refine the layout. Without a floor,
the requested number of generations is used, subject to the tile limit. P1 uses φ²
decomposition steps, and P2 and P3 each use φ-scale decomposition steps.
For P2, the reported edge is the shorter side of each kite or dart; its longer
side is φ times that length. The summary reports the actual edge alongside the
configured minimum, and the actual generation count alongside the requested
count. The minimum is a floor, not a value that changes during generation;
the actual edge can be larger when the requested generations are insufficient
to reach it. Height defaults to width when omitted, so an oval requires unequal
width and height to appear non-circular.

## Python API

`create_layout_spec(overrides)` accepts an optional nested dictionary with the
same `layout`, `p1`, `p2`, and `p3` fields used by the typed settings models.
It resolves configured defaults and merges partial color overrides before
constructing a `LayoutSpec`. The Python helper defaults an omitted minimum edge
to zero (no floor), unlike the CLI and dashboard. Explicit overrides still take
precedence. The settings models reject invalid field types and choices;
geometry is validated when the layout is built.

The exported `LayoutSpec` constructor is a lower-level contract: every field is
required, and only `edge_profile` may be `None` (no shared profile). Retained
legacy flags can still select a profile. Supply
`min_tile_edge=0` for no floor and all colors needed by the selected design.
Missing colors raise a validation error rather than falling back in layout
generation. This is a breaking change for direct callers that relied on
constructor defaults.

The direct P1/P2/P3 generators and `profiled_edge` likewise require all
arguments, including profile controls even when not active. P2/P3 accept
`profile_kind=None` for no shared profile; P3's legacy `parabolic` flag can
still select its prototype. Other generator arguments are non-null.
These functions take geometry-specific inputs and return tiles with their
effective edge and generation count; they do not produce full layout SVGs.

## Output contract

Each successful CLI or **Save three SVGs** dashboard action writes three SVGs
and a TOML preset in one output folder, with the same randomly generated
eight-character uppercase alphanumeric ID:

1. `<id>_borders.svg`
2. `<id>_tiles_bleed.svg`
3. `<id>_combined_preview.svg`
4. `<id>.cfg`

The dashboard's separate **Save PNG** action writes `<id>.png`, a transparent
300 DPI rasterization of the combined preview. PNG dimensions follow the
physical SVG dimensions, including preview padding. The browser export is
limited to 12,000 pixels per side, 80 megapixels, and 64 MB.

The default folder is `images`, configured by `DEFAULT_OUTPUT_DIRECTORY` in
`config.py`. The CLI accepts `--out-dir`; the dashboard accepts a relative
folder within the working directory. The dashboard can also save a preset
without SVGs, suggesting `<id>.cfg` and allowing a descriptive suffix after a
hyphen, underscore, or space. Saved names use ASCII letters, digits, spaces,
hyphens, underscores, and periods after the ID.

The dashboard lists `.cfg` files in its selected folder; copying a preset into
that folder makes it selectable. Loading replaces the current design after
confirmation and retains the selected folder. The CLI does not load presets;
the Python settings API accepts an explicit preset path. Presets containing the
removed `[output].prefix` field are rejected.

Writers reserve IDs and do not replace existing files. They stage complete
contents in the output folder, then publish using filesystem hard links; the
filesystem must support hard links. On a publication error they remove files
created by that attempt. Publication of four separate files is not atomic:
a process crash or failed cleanup can leave a partial set, staging directory,
or reservation file requiring manual inspection. Presets record resolved
settings, not a guarantee of byte-identical output across application or
dependency versions.

The combined preview clips the tiles to the inner field and shows the borders
in place. It is a visualization, not a cutting pattern; the separate borders
and tiles-with-bleed SVGs retain their cutting and trim references.

The CLI also prints a summary including:

- family
- resolved edge length and configured minimum
- actual and requested generation/layer counts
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
Inspect layouts before fabrication.

### Matching-edge experiments

The dashboard or `DEFAULT_EDGE_PROFILE` in `config.py` selects one edge style
for the entire P1, P2, or P3 pattern: `straight`, `parabolic`, `spike`,
`spikes-and-arcs`, or `puzzle` (a polygonal puzzle-piece approximation).
The dashboard can save edited settings as a preset.

The `spike` style uses small, off-center triangular points. The
`spikes-and-arcs` style uses rounded semicircular tabs for class `0` and
triangular points for classes `1` and `2`; matching edges use complementary
features. It is separate from the parabolic and spike-only styles.
The parabolic profile is skewed toward one endpoint, rather than symmetric
about the chord midpoint. Its skew direction depends on the edge class and is
reversed for complementary labels.

Each family's matching information determines the profile class and direction:
P1 uses its signed edge labels, P2 uses vertex colors and edge lengths, and P3
uses vertex roles and arrow directions. Classes `0`, `1`, and `2`
have depths of 3.5%, 5.5%, and 7.5% of the straight edge length; at positive
parabolic intensity, positive P1 labels protrude and negative labels indent.
Matching edges have the same
shared boundary. Profiles scale with each edge's chord, including P2's unequal
side lengths. The reported edge is the original straight chord, not the longer
profiled edge. For parabolic edges, the dashboard slider can change depth to
125% of the original. The supported range is -225 to 225%, with 0% at the
slider midpoint producing straight edges. Negative values reverse the curves;
matching boundaries remain complementary. Existing positive values retain
their previous appearance. The slider changes only parabolic edges; its value is
retained when another style is selected.

Set the dashboard apex slider to 50 to center the deepest point. Values from 25 to 75 move
it along the chord; 30 preserves the previously configured shape. The value
is mirrored for class `1` and complementary labels so adjacent edges match.
The apex and intensity can be adjusted independently, but some combinations
produce intersecting or overlapping tiles; if rejected, adjust the apex or
move intensity toward zero. The usable extremes depend on the tiling, and
neither slider endpoint is guaranteed valid with an arbitrary setting of the
other. Like intensity, apex position is retained when selecting another style.
Every save gets a new ID regardless of profile. The tiles SVG viewport includes
all selected whole tiles, and the borders SVG is unchanged.

All profiles use straight SVG segments. The parabolic profile uses 32
segments; before rounding, its maximum deviation from the ideal parabola is
less than 0.00030 times the edge chord throughout the supported ranges. The
semicircular arcs use 16 segments and deviate by less than 0.00017 times the
edge chord. The spike and puzzle profiles are defined directly by straight
segments. Geometry is rounded to the family
precision grid and SVG coordinates to five decimal places in the selected
units. Finite tests check matching boundaries, coverage, and overlap,
but do not prove global extendability or that mismatched physical pieces
cannot be forced together. Account for tool width, material, and fit
tolerances, and inspect designs before fabrication.

P2 begins with five kites (`sun`) or five darts (`star`) around the center.
Its triangle-based decomposition completes boundary halves to produce whole
kites and darts; the center motif can change with decomposition. P2 uses the
same conservative bleed-zone disk as P1. Its coordinates are rounded to a grid
of `1e-9` times the shorter tile edge; candidate tiles are deduplicated at
`1e-7` of that edge. Coverage and overlap use the same area tolerances as P1,
and generation stops with an explicit error above 20,000 tiles. Set
P2 colors can be changed in the dashboard or with `--kite-color` and `--dart-color`.

P3 decomposes marked triangular halves and completes them into whole thick and
thin rhombs. Both `sun` and `star` start with five thick rhombs around the
center, but use different vertex markings, producing different patterns after
decomposition. P3 uses the same conservative bleed-zone disk,
precision grid, coverage and overlap tolerances, and 20,000-tile limit as P2.
For shared edge profiles, adjacent P3 tiles reuse the same boundary coordinates
to prevent rounding gaps from affecting the coverage check.

### P3 color differentiation

Enable the dashboard sun highlight (or pass `--p3-sun-highlight`) to
split thick-rhomb suns into two deterministic classes based on P3 marked
vertices. Configure their colors in the dashboard or with `--sun-white-color`
and `--sun-black-color`.

The dashboard's **P3 differentiations** section also offers orientation and
vertex valence coloring. These rules are off by default. Configure
`orientation_1_color` through `orientation_5_color` and `vertex_3_color`
through `vertex_7_color` with six-digit hex colors. These colors are preserved
without quantization.

Orientation groups both rhomb shapes into five classes by the direction of
their marked diagonal, before the layout rotation. Vertex valence is the
number of rhombs meeting at a junction. Each rhomb uses the *highest* valence
among its complete junctions; incomplete outer-patch junctions are ignored.
Consequently, a valence can occur in the pattern without its color appearing,
if every rhomb touching it also touches a higher-valence junction. A rhomb
without a complete junction falls through to the next rule or its base color.
The classifications use the original straight corners, before edge profiling
and clipping; they are not the named P3 vertex figures.

`color_priority` is a comma-separated permutation of `sun`, `orientation`,
and `vertex` (default `sun,orientation,vertex`). In the dashboard, each rule
can be off or assigned a unique priority from 1 to 3; lower numbers take
precedence. The first enabled rule that matches a rhomb determines its color;
otherwise its thick or thin base color is used. Orientation matches every
rhomb, so it hides any lower-priority rule.
P1 and P2 do not use these P3-specific rules.

## Error behavior

- Invalid dimensions, border parameters, or unsupported tiling paths fail fast.
- User-facing CLI errors should remain concise and actionable.
