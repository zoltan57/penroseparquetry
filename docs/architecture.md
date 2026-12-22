# Architecture

## Runtime shape

The CLI and local browser dashboard share the same layout pipeline:

1. The CLI or dashboard reads defaults and applies user-supplied settings.
2. `LayoutSpec` is assembled as the typed input contract.
3. `build_layout` generates geometry and tiled pieces.
4. SVG renderer functions produce in-memory SVG payloads; file-writer helpers persist them as output artifacts.

## Module responsibilities

- `src/penroseparquetry/layout.py`
  - core layout data models (`LayoutSpec`, `LayoutResult`, `TilePiece`)
  - shape and border construction
  - tile generation orchestration (P1/P2/P3)
  - SVG rendering (in-memory) and SVG writing helpers
- `src/penroseparquetry/config.py`
  - shared application defaults, tile palette, and shared geometry limits
- `src/penroseparquetry/settings.py`
  - typed settings and source resolution for CLI, dashboard, and Python API
  - conversion from validated settings to a fully specified `LayoutSpec` and preset serialization
- `src/penroseparquetry/output.py`
  - shared ID reservation and non-overwriting publication of SVGs, PNGs, and presets
- `src/penroseparquetry/colors.py`
  - compatibility exports for the shared tile palette
- `src/penroseparquetry/p3_tiling.py`
  - P3 marked-rhomb decomposition, rotation, and geometry checks
- `src/penroseparquetry/p1_tiling.py`
  - labelled P1 prototile composition, patch generation, and geometry checks
  - P1 tile identifiers and layout color keys use the `p1_` prefix, like P2 and P3
- `src/penroseparquetry/p2_tiling.py`
  - independent P2 kite-and-dart decomposition, rotation, and geometry checks
- `src/penroseparquetry/edge_profiles.py`
  - shared normalized edge profiles, scaled to individual edge chords
- `src/penroseparquetry/penrose_workflow.py`
  - shared Penrose request validation, coverage checks, and patch-growth loop
  - normalized half-tile workflow used by P2 and P3
- `src/penroseparquetry/cli.py`
  - argument parsing and CLI entrypoint
- `src/penroseparquetry/ui/`
  - local loopback HTTP boundary and browser dashboard
  - dashboard input conversion, preset loading, and save orchestration

The generators validate the request, create a centered seed, assess the patch,
and refine until coverage is sufficient or the generation limit is reached.
They then scale if necessary, rotate, and validate final coverage. P1 assesses
rotated polygons against the target disk at each step; P2 and P3 assess the
unrotated patch's inradius, then rotate and check the final patch. Each family
retains its own seed and decomposition rules.

The CLI and dashboard resolve app defaults before constructing `LayoutSpec`.
The public `create_layout_spec` helper does the same for Python callers, except
that an omitted minimum edge means no floor. The low-level constructor and
generators require explicit values. Algorithm-specific constants used by only
one module stay private to that module; shared limits remain in configuration.

## Boundary rules

1. Core geometry modules must not depend on UI frameworks.
2. CLI/module boundary handles user input normalization and error display.
3. UI code calls core layout/generation APIs rather than duplicating algorithms.

## Planned pattern-generator architecture

The common generator interface and responsibilities below are a design direction;
the decomposition sections describe the current implementations. Treat P1, P2,
and P3 as independent pattern generators, with room for other aperiodic tilings
and parquetry patterns. A generator owns its tile definitions, construction
rules, validation, and any family-specific deflation methods; it does not depend on
another generator's algorithms. P1 uses labelled decomposition; P2 and P3 each
use their own triangular half-tiles.

### P3 decomposition

The P3 generator uses the marked B-triangle and rhomb relationships in
Grünbaum and Shephard, *Tilings and Patterns*, section 10.3, figures 10.3.14
and 10.3.16. Each φ-scale step subdivides triangular halves, completes rhombs
across their axes, and deduplicates shared tiles. Both seeds consist of five
thick rhombs; their different vertex markings lead to distinct substitutions.
Tests check rhomb geometry, vertex colors, matching arrow directions, shared
edges, coverage, and overlap.

The shared experimental profiles use the vertex and arrow markings to select
complementary boundaries before validation and tile filtering.

### P2 decomposition

The P2 generator uses kite and dart geometry and triangular decomposition from
Grünbaum and Shephard, *Tilings and Patterns*, section 10.3, figures 10.3.10,
10.3.14 and 10.3.19. Each φ-scale step subdivides triangular halves, completes
children across their symmetry axes, and deduplicates shared tiles. It starts
from a centered five-kite sun or five-dart star. Geometry tests check side
ratios, areas, matching vertex colors through multiple generations and rotations,
edge-to-edge joins, coverage, and overlap. For whole P2 tiles, matching vertex
colors implement the rule shown in figure 10.3.10; the additional arrow
condition in figure 10.3.14 applies to their triangular halves. These finite
checks do not prove global extendability. P2 is independent of the P1 and
P3 generators. Its experimental profiles derive class and direction from
vertex colors and individual edge lengths.

### P1 decomposition

The [Tilings Encyclopedia P1 entry](https://tilings.math.uni-bielefeld.de/substitution/penrose-pentagon-boat-star/)
describes six prototiles and an inflation factor of `(3 + sqrt(5)) / 2` (φ²).

The implementation derives the six labelled composition patches from Grünbaum
and Shephard, *Tilings and Patterns*, section 10.3, figures 10.3.2, 10.3.4 and
10.3.5. The book also describes a distinct 1/φ semi-decomposition; the code uses
the φ² composition patches, not that alternate method. Each step enlarges a
patch and replaces its parent tiles with original-scale children. Parent and
child boundaries need not coincide. The generator applies the requested number
of steps until it reaches the minimum edge, scales the patch to cover a
conservative disk around the requested area, and validates coverage and
non-overlap within the tolerances in the [CLI contract](cli_and_config.md).
The selected seed is centered; `sun` denotes the pentagon seed.

The composition handles all six labelled types, including children that extend
across parent edges. Tests check adjacent patches, matching labels, and repeated
generations; finite checks do not prove global extendability.

The shared edge experiment uses each retained P1 label to create a
complementary parabolic, triangular, mixed spike-and-arc, or puzzle-piece profile before coverage
checks and tile filtering. One profile shape is selected for the whole pattern.
It does not change the decomposition. The
[CLI contract](cli_and_config.md#matching-edge-experiments) describes the
shared dashboard and configured default and its limitations.

### Responsibilities and interface

- **Generator:** accept a requested coverage region, physical scale, and applicable
  pattern-specific options; produce tile geometry and tile-type identifiers, plus
  effective generation settings where relevant. Report invalid requests or inability
  to meet the generator's coverage requirements explicitly.
- **Shared layout:** select the generator, build the furniture shape, borders and
  bleed region, and translate generated tiles into the layout result. Keep general
  geometry utilities shared only when they are genuinely independent of pattern rules.
- **Presentation and export:** apply colors and write SVGs outside the generators.
  CLI and UI code should use the same layout interface.

See the [proposed generator contract](pattern_generator_contract.md) for request,
result, coverage, and open design decisions. Do not require every future pattern to
use Penrose terminology, deflation, or the same configuration parameters. Static
selection is sufficient initially; plugin discovery is not required.

### Future work

1. Define and document the common request/result contract and coverage expectations,
   retaining room for pattern-specific options.
2. Maintain focused regression checks for the CLI/SVG contracts and all tiling
   families, without treating output as proof of mathematical correctness.
3. Keep generator-specific logic separate from shared layout.
4. Continue validating the family-specific algorithms. Test tile geometry,
   matching rules, coverage, and edge cases
   against independently established mathematical expectations.
5. Add future pattern generators through the same general interface, expanding it
   only when a concrete pattern requires it.

### P3 provenance

The P3 implementation was developed with exposure to third-party source code;
it is not a formal clean-room implementation. Consult legal advice about
attribution and licensing obligations.

## Local dashboard

The dashboard serves static assets on loopback with a per-process request token
and checks request origin and host. It binds to an automatically chosen port by
default. The browser debounces edits, serializes preview requests, and ignores
obsolete responses; the server serializes geometry generation. Saving SVGs
also saves their preset; saving a preset alone is a separate action. Each preview response contains the
combined, tiles-with-bleed, and borders SVGs, so the browser can switch views
without regenerating. Dashboard output folders must resolve inside the working
directory. The preset selector lists `.cfg` files in the selected folder and
saves never replace existing files. The CLI remains independently usable.

Framework-neutral building blocks remain available:

- `ui.dashboard.DashboardState` wraps editable `LayoutSpec` values.
  `to_layout_spec()` validates and copies them, using width as diameter and
  height for a circle while retaining the stored height in the dashboard state.
  `with_units()` returns a converted copy, including borders, bleed, and the
  minimum edge so the physical design does not change. A blank dashboard
  minimum resolves to the configured default before conversion.
- `ui.preview.PreviewService` coordinates preview requests on one UI thread.
  Before `generate()`, edits do not schedule previews. `generate()` returns an
  immediate request; `edit(state, now)` returns a debounced request with a
  `ready_at` deadline (default delay 0.3 seconds). The caller uses the same
  monotonic clock for `edit()` and `start()`, schedules the timer, and only
  sends a request returned by `start()` to a worker. Run `render_preview()` on
  that worker, then report success or failure on the UI thread through
  `succeed()` or `fail()`. Obsolete requests cannot replace current state.
  The service retains the last successful image during pending, running, and
  failed requests. The image includes its request spec, layout result (including
  effective edge and generation count), and combined SVG.

`PreviewService` is a scheduler-neutral contract for potential future clients;
the browser implements its own debounce and stale-response handling and calls
the shared `render_preview()` function. The caller owns timer and worker
lifecycle and must surface failures. Requests snapshot dashboard state; callers
must not mutate returned requests.
