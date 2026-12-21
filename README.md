# Penrose Parquetry

Generate Penrose-based parquetry veneer layout SVGs for furniture shapes.

## What this project does

- Builds layouts for `circle`, `oval`, and `rectangle` shapes.
- Supports Penrose tiling families:
  - **P3** (thick/thin rhombs)
  - **P2** (kites and darts)
  - **P1** (pentagons, stars, boats, diamonds)
- Produces three SVG artifacts per run:
  - borders
  - tiles + bleed
  - combined preview

The generators check coverage and overlap, and tests check selected geometries
and matching rules. Inspect designs before fabrication.

## Quickstart

### 1) Install dependencies

Requires Python 3.12 or newer and [uv](https://docs.astral.sh/uv/).

```bash
uv sync --locked
```

### 2) Run with built-in defaults

```bash
uv run penroseparquetry
```

This intentionally uses typed built-in defaults (P3 family, 560 mm circle) unless overridden.
To start from the shipped hand-edited preset, pass:

```bash
uv run penroseparquetry --preset presets/p1-rectangle-914x610-mm.cfg
```
### 3) Run with CLI overrides

```bash
uv run penroseparquetry --shape oval --width 406.4 --height 300 --units mm --tiling-family P1 --ngen 3 --min-edge 25 --out-dir images
```

`ngen` controls tile density until the minimum tile edge is reached. The configured
minimum defaults to 25.4 in the selected units, including when the dashboard field
is blank. If height is omitted, it defaults to width; specify both dimensions for
a non-circular oval.

Add `--edge-profile parabolic` (or `spike`, `spikes-and-arcs`, or `puzzle`) to experiment with
matching-edge profiles for any family. The default is `straight`; profiles can
also be selected in the dashboard or saved in the config. See the
[CLI contract](./docs/cli_and_config.md#matching-edge-experiments) for
limitations and the earlier family-specific prototypes.

### Dashboard

```bash
uv run penroseparquetry-ui
```

The local dashboard opens in a browser with built-in defaults. Pass
`--preset path` to load a TOML preset (`.cfg` extension supported), or
`--no-browser` to print the local URL instead. Stop the server with Ctrl+C.
It listens only on `127.0.0.1`; keep it running while using the dashboard.

Select **Generate** to start the preview. Subsequent edits regenerate it after a
short pause; the last successful image remains visible during generation or
errors. Use the mouse wheel or zoom buttons and drag to pan. Circle width is
the diameter, and changing units converts dimensions, including the minimum
edge and border widths. Hex colors can be entered with or without `#`; swatches
show the web-safe colors actually used.
For P3, enable the optional sun-highlight toggle in Tile colors to split
thick-rhomb suns into two deterministic accent classes with separate colors.
Optional orientation and vertex-valence colors can also be enabled there; the
selected priority determines which enabled rule colors each tile. See the
[coloring contract](./docs/cli_and_config.md#p3-color-differentiation) for
classification details and limitations.
The summary reports the effective edge and generation count. The edge profile
selector applies one experimental profile to the whole pattern.
For parabolic edges, adjust intensity with the slider or numeric field:
100% is the original depth; 0% is straight and negative values reverse the
curves. The range is -225–225%; some combinations are rejected if tiles intersect.
The apex-position slider moves the deepest point along the edge; 50% is
symmetric. Its range is 25–75%, and the default is 40%.

Choose **Combined**, **Tiles + bleed**, or **Borders** to switch views without
regenerating. The combined view shows tiles trimmed to the inner field, with
borders in place; the individual views show the separate cutting patterns.
Switching views fits the selected pattern to the preview window.

**Save three SVGs** writes to the selected relative folder under the working
directory, using the same filename templates as the CLI. Existing files with
matching names are replaced after confirmation. **Download preset (.cfg)** exports
the current settings as TOML without rewriting any existing source file.
Reset restores the settings loaded on startup; Restore defaults uses the CLI
defaults. For safety, the dashboard requires a relative output folder inside
the working directory; existing configurations with absolute output folders
must be changed to a relative folder before opening the dashboard.

## Outputs

The default prefix is
`[tiling_family]_[seed]x[ngen]_[shape][width]x[height][units]`.
Override it with `--prefix` or the preset's `output.prefix`; see the
[CLI contract](./docs/cli_and_config.md#output-contract) for available macros.
Each successful run writes:

1. `<prefix>_borders.svg`
2. `<prefix>_tiles_bleed.svg`
3. `<prefix>_combined_preview.svg`

The combined SVG is a finished-design visualization; the two cutting SVGs
retain their bleed and trim guides.

## Documentation

- Docs index: [docs/index.md](./docs/index.md)
- Requirements: [docs/requirements.md](./docs/requirements.md)
- Architecture: [docs/architecture.md](./docs/architecture.md)
- CLI + config contract: [docs/cli_and_config.md](./docs/cli_and_config.md)
- Design intent + references: [docs/design_intent_and_references.md](./docs/design_intent_and_references.md)
