# CLI and Configuration Contract

## CLI entrypoint

- Package entrypoint: `penroseparquetry`
- Preset option: `--preset path/to/file.cfg` (explicit only; no implicit lookup)
- Startup precedence per field: explicit CLI flags > selected preset > `PARQUETRY_` environment values > typed defaults.
- Presets are TOML files (the `.cfg` extension is still used).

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
- `width` > 0
- `height` > 0 (defaults to width when omitted)
- `bleed` must be finite and >= 0
- `ngen` >= 0: requested decomposition generations; fewer are used if the
  minimum edge has already been reached
- `min_tile_edge` > 0: minimum physical tile edge, set with `--min-edge`.
  The built-in default is 25.4 in the selected units; a blank dashboard field
  also uses that default. Direct `LayoutSpec` callers must supply this value.
- up to 3 border entries

`ngen` controls tile density for all three families. Once the minimum edge is
reached, increasing `ngen` does not further refine the layout. P1 uses φ²
decomposition steps, and P2 and P3 each use φ-scale decomposition steps.
For P2, the reported edge is the shorter side of each kite or dart; its longer
side is φ times that length. The summary reports the actual edge alongside the
configured minimum, and the actual generation count alongside the requested
count. The minimum is a floor, not a value that changes during generation;
the actual edge can be larger when the requested generations are insufficient
to reach it. Height defaults to width when omitted, so an oval requires unequal
width and height to appear non-circular.

## Output contract

The default prefix is
`[tiling_family]_[seed]x[ngen]_[shape][width]x[height][units]`, such as
`P1_starx6_rectangle914x610mm`. An explicit `--prefix` or preset
`output.prefix` overrides it. Both accept macros in square brackets, using
configuration parameter names:

```toml
[output]
prefix = "[tiling_family]x[ngen]_[shape][width]x[height]"
```

For example, `P1x6_rectangle914x610` is followed by the output suffix below.
Do not include `*.svg` in the prefix: the suffix and extension are automatic.
Macros use requested settings after CLI overrides, not the generator's effective
generation count or tile edge. Defaults are resolved, including height, bleed,
and minimum edge. Supported names are layout options (`shape`, `width`, `height`,
`units`, `bleed`, `ngen`, `min_tile_edge`, `seed`, `rotate`, `tiling_family`),
`edge_profile`, `parabolic_intensity`, `parabolic_apex`, `border_1` through
`border_3`, color options in the family sections, and
`out_dir`. Border macros use the selected bands in order and are blank for
absent bands. Filename-invalid characters in macro values become underscores;
for example, `5:#003300` becomes `5_#003300`. Literal path separators and
invalid filename characters, malformed macros, and unknown names are errors.
`prefix` cannot reference itself. A CLI `--prefix` replaces the preset
template. The CLI rejects an empty prefix; when the dashboard loads a preset
with an empty prefix, it uses the built-in default.

Each successful run writes:

1. `<prefix>_borders.svg`
2. `<prefix>_tiles_bleed.svg`
3. `<prefix>_combined_preview.svg`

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

Run, for example:

```bash
uv run penroseparquetry --tiling-family P2 --edge-profile parabolic --prefix trial
```

The CLI, preset `[layout] edge_profile`, and dashboard select one edge style
for the entire P1, P2, or P3 pattern: `straight`, `parabolic`, `spike`,
`spikes-and-arcs`, or `puzzle` (a polygonal puzzle-piece approximation).
`--edge-profile straight`
overrides a profiled preset value. Preview and SVG saving do not mutate a source
preset; use the dashboard preset download action to export edited settings.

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
profiled edge. For parabolic edges, `--parabolic-intensity 125`, preset
`[layout] parabolic_intensity = 125`, or the dashboard slider changes depth to
125% of the original. The supported range is -225 to 225%, with 0% at the
slider midpoint producing straight edges. Negative values reverse the curves;
matching boundaries remain complementary. Existing positive values retain
their previous appearance. The slider changes only parabolic edges; its value is
retained when another style is selected. Different intensities using the same
prefix overwrite the same filenames. The legacy `--p3-parabolic` prototype is
unchanged and does not use this setting.

Set `--parabolic-apex 50`, preset `[layout] parabolic_apex = 50`, or the
dashboard apex slider to center the deepest point. Values from 25 to 75 move
it along the chord; 30 preserves the previously configured shape. The value
is mirrored for class `1` and complementary labels so adjacent edges match.
The apex and intensity can be adjusted independently, but some combinations
produce intersecting or overlapping tiles; if rejected, adjust the apex or
move intensity toward zero. The usable extremes depend on the tiling, and
neither slider endpoint is guaranteed valid with an arbitrary setting of the
other. Like intensity, apex position is retained when selecting another
style and does not change the output filename. The legacy `--p3-parabolic`
prototype does not use the apex setting.

Profiled outputs add `_profiled_<style>` after the requested prefix, for
example `trial_profiled_parabolic_tiles_bleed.svg`. Ordinary straight-edged
files remain separate. The tiles SVG viewport includes the whole selected
tiles, and the borders SVG is unchanged.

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

The earlier CLI-only P1 option `--p1-profiled` remains available; it defaults
to `spike` and accepts `parabolic` or `puzzle`. Its output suffix is
`_profiled` for spike and `_profiled_<style>` otherwise. The older
`--p3-parabolic` prototype described below uses different curve depths.
Either legacy option overrides a configured shared profile, and the CLI
rejects combining profile options.

P2 begins with five kites (`sun`) or five darts (`star`) around the center.
Its triangle-based decomposition completes boundary halves to produce whole
kites and darts; the center motif can change with decomposition. P2 uses the
same conservative bleed-zone disk as P1. Its coordinates are rounded to a grid
of `1e-9` times the shorter tile edge; candidate tiles are deduplicated at
`1e-7` of that edge. Coverage and overlap use the same area tolerances as P1,
and generation stops with an explicit error above 20,000 tiles. Set
`kite_color` and `dart_color` in the `[p2]` preset section.

P3 decomposes marked triangular halves and completes them into whole thick and
thin rhombs. Both `sun` and `star` start with five thick rhombs around the
center, but use different vertex markings, producing different patterns after
decomposition. P3 uses the same conservative bleed-zone disk,
precision grid, coverage and overlap tolerances, and 20,000-tile limit as P2.
For shared edge profiles, adjacent P3 tiles reuse the same boundary coordinates
to prevent rounding gaps from affecting the coverage check.

### P3 color differentiation

Set `sun_highlight = true` in `[p3]` (or pass `--p3-sun-highlight`) to
split thick-rhomb suns into two deterministic classes based on P3 marked
vertices. Configure their colors with `[p3] sun_white_color` and
`sun_black_color` (or `--sun-white-color` and `--sun-black-color`).

The dashboard's **Tile colors** section also offers P3 orientation and vertex
valence coloring. Both are off by default. In `[p3]`, use
`orientation_highlight = true` and `vertex_highlight = true`; configure
`orientation_1_color` through `orientation_5_color` and `vertex_3_color`
through `vertex_7_color` with six-digit hex colors. These use the same
web-safe snapping as other tile colors.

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
and `vertex` (default `sun,orientation,vertex`). The first enabled rule that
matches a rhomb determines its color; otherwise its thick or thin base color
is used. Orientation matches every rhomb, so it hides any lower-priority
rule. Presets downloaded from the dashboard are also read by the CLI.
P1 and P2 do not use these P3-specific rules.

### P3 parabolic-edge experiment

Run, for example:

```bash
uv run penroseparquetry --tiling-family P3 --p3-parabolic --prefix trial
```

This CLI-only option replaces the straight P3 rhomb edges with complementary
quadratic profiles derived from the existing vertex colors and edge arrows.
It rejects P1 and P2. It is not a preset or dashboard setting. The reported
tile edge is the length of the straight chord between its original vertices.

The three filenames use the suffix `_parabolic` after the requested prefix,
for example `trial_parabolic_tiles_bleed.svg`; running with the same prefix
without the option writes the ordinary, straight-edged files separately. The
tiles SVG's viewport includes the whole curved tiles selected by the bleed
zone. The borders SVG is unchanged.

Each parabolic edge is approximated with 32 straight SVG segments, not an
exact SVG curve. Before coordinate rounding, the maximum approximation error
is less than 0.00006 times the tile edge. Geometry is subsequently rounded to
the P3 precision grid and SVG coordinates to five decimal places in the
selected units. Coverage, overlap, and finite local edge-matching tests are
promising, but do not prove global extendability or equivalence to any
published curved-tile construction. Inspect and validate the exported designs
and tolerances before fabrication.

## Error behavior

- Invalid dimensions, border parameters, or unsupported tiling paths fail fast.
- User-facing CLI errors should remain concise and actionable.
