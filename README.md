# Penrose Parquetry

Generate Penrose-based parquetry veneer layout SVGs for furniture shapes.

## What this project does

- Builds layouts for `circle`, `oval`, and `rectangle` shapes.
- Supports Penrose tiling families:
  - **P3** (thick/thin rhombs)
  - **P2** (kites and darts)
  - **P1** (pentagons, stars, boats, diamonds)
- Produces three SVG artifacts and a matching settings preset per run:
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

This uses the defaults in `src/penroseparquetry/config.py` (P3 family, 560 mm
circle) unless overridden on the command line.
### 3) Run with CLI overrides

```bash
uv run penroseparquetry --shape oval --width 406.4 --height 300 --units mm --tiling-family P1 --ngen 3 --min-edge 25 --out-dir images
```

`ngen` controls tile density until the minimum tile edge is reached. The configured
minimum defaults to 25.4 in the selected units, including when the dashboard field
is blank. If height is omitted, it defaults to width; specify both dimensions for
a non-circular oval. Set `--min-edge 0` to use the requested generations
without a minimum edge floor.

Select matching-edge profiles in the dashboard or set the default in
`config.py`. See the [profile contract](./docs/cli_and_config.md#matching-edge-experiments)
for limitations.

### Dashboard

```bash
uv run penroseparquetry-ui
```

The local dashboard opens in a browser with built-in defaults. Stop the server with Ctrl+C.
It listens only on `127.0.0.1`; keep it running while using the dashboard.

The dashboard uses left-side design controls, a center preview, and a
collapsible right-side Colors & Borders panel. On narrow windows, the right
panel starts collapsed. Select **Generate** to start the preview; subsequent
edits regenerate it after a short pause, and the last successful image remains
visible during generation or errors. Use the mouse wheel or zoom buttons and
drag to pan. Circle width is the diameter, and changing units converts
dimensions, including the minimum edge and border widths. The rotation dial
supports continuous adjustment and keyboard control.

The color panel offers named interior-style palettes grouped into earth tones,
pastels, muted neutrals, coastal, botanical, and jewel tones. Choosing one
applies its swatches across tile, differentiation, and border colors; every
color can still be edited individually. Six-digit hex colors are used as
selected, without web-safe snapping. P3 differentiations use Off or unique
priority positions 1–3. See the
[coloring contract](./docs/cli_and_config.md#p3-color-differentiation) for
classification details and limitations.
The summary reports the effective edge and generation count. The edge profile
selector applies one experimental profile to the whole pattern.
For parabolic edges, adjust intensity with the slider: 100% is the configured
default depth; 0% is straight and negative values reverse the curves. The range
is -225–225%; some combinations are rejected if tiles intersect. The
apex-position slider moves the deepest point along the edge; 50% is symmetric.
Its range is 25–75%, and the configured default is 40%.

Choose **Combined**, **Tiles + bleed**, or **Borders** to switch views without
regenerating. The combined view shows tiles trimmed to the inner field, with
borders in place; the individual views show the separate cutting patterns.
Switching views fits the selected pattern to the preview window.

**Save PNG** writes a transparent 300 DPI raster image of the combined preview
to the selected folder. **Save three SVGs** writes the last successful design
and its matching `.cfg` preset there. **Save preset** saves the current settings
with a suggested ID; add descriptive text to its filename in the dialog.
Choose a `.cfg` file from the preset dropdown and select **Load preset** to
replace the current settings. The dropdown lists files in the selected output
folder; copy presets there to make them selectable.
Reset restores the last loaded settings; Restore defaults uses the CLI defaults.
For safety, the dashboard requires a relative output folder inside the working
directory. The default folder is `images`, set in `config.py`.

### Python API

Use `create_layout_spec` to resolve configuration defaults and optional design
overrides before generating a layout:

```python
from penroseparquetry import build_layout, create_layout_spec

spec = create_layout_spec({
    "layout": {"shape": "rectangle", "width": 120, "height": 100,
               "tiling_family": "P2", "min_tile_edge": 25},
    "p2": {"kite_color": "#663300"},
})
result = build_layout(spec)
```

An omitted Python API minimum edge means no floor; pass a value explicitly to
set one. The low-level `LayoutSpec` constructor and direct tiling/profile
functions require all arguments. See the [API contract](./docs/cli_and_config.md#python-api)
for details.

## Outputs

Each successful CLI or dashboard save writes files sharing a randomly generated,
eight-character alphanumeric ID, for example:

1. `A7K2M9Q4_borders.svg`
2. `A7K2M9Q4_tiles_bleed.svg`
3. `A7K2M9Q4_combined_preview.svg`
4. `A7K2M9Q4.cfg`

Existing files are not replaced. Presets save resolved design settings, but
future application or dependency versions may render them differently. See
the [output contract](./docs/cli_and_config.md#output-contract) for failure
and filesystem limitations.

The combined SVG is a finished-design visualization; the two cutting SVGs
retain their bleed and trim guides.

## Documentation

- Docs index: [docs/index.md](./docs/index.md)
- Requirements: [docs/requirements.md](./docs/requirements.md)
- Architecture: [docs/architecture.md](./docs/architecture.md)
- CLI + config contract: [docs/cli_and_config.md](./docs/cli_and_config.md)
- Design intent + references: [docs/design_intent_and_references.md](./docs/design_intent_and_references.md)
- Pattern generator proposal: [docs/pattern_generator_contract.md](./docs/pattern_generator_contract.md)
