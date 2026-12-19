# Architecture

## Runtime shape

The CLI and local browser dashboard share the same layout pipeline:

1. `penroseparquetry.cli` reads config + CLI overrides through the package entrypoint.
2. `LayoutSpec` is assembled as the typed input contract.
3. `build_layout` generates geometry and tiled pieces.
4. SVG renderer functions produce in-memory SVG payloads; file-writer helpers persist them as output artifacts.

## Module responsibilities

- `src/penroseparquetry/layout.py`
  - core layout data models (`LayoutSpec`, `LayoutResult`, `TilePiece`)
  - shape and border construction
  - tile generation orchestration (P1/P2/P3)
  - SVG rendering (in-memory) and SVG writing helpers
- `src/penroseparquetry/p3_tiling.py`
  - P3 marked-rhomb decomposition, rotation, and geometry checks
- `src/penroseparquetry/p1_tiling.py`
  - labelled P1 prototile composition, patch generation, and geometry checks
- `src/penroseparquetry/p2_tiling.py`
  - independent P2 kite-and-dart decomposition, rotation, and geometry checks
- `src/penroseparquetry/penrose_workflow.py`
  - shared Penrose request validation, coverage checks, and patch-growth loop
  - normalized half-tile workflow used by P2 and P3
- `src/penroseparquetry/cli.py`
  - user-facing CLI boundary, shared defaults, and config handling
- `src/penroseparquetry/ui/`
  - local loopback HTTP boundary and browser dashboard
  - dashboard input conversion, explicit config persistence, and SVG exports

The generators validate the request, create a centered seed, assess the patch,
and refine until coverage is sufficient or the generation limit is reached.
They then scale if necessary, rotate, and validate final coverage. P1 assesses
rotated polygons against the target disk at each step; P2 and P3 assess the
unrotated patch's inradius, then rotate and check the final patch. Each family
retains its own seed and decomposition rules.

## Boundary rules

1. Core geometry modules must not depend on UI frameworks.
2. CLI/module boundary handles user input normalization and error display.
3. UI code calls core layout/generation APIs rather than duplicating algorithms.

## Planned pattern-generator architecture

The following is a design direction, not a description of the current implementation.
Treat P1, P2, and P3 as independent pattern generators, with room for other aperiodic
tilings and parquetry patterns. A generator owns its tile definitions, construction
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
edges, coverage, and overlap. P3 is experimental.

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
existing P3 generators and is experimental.

### P1 decomposition and previous findings

The previous placement algorithm did not ensure full coverage. For a 120 x 100 mm
rectangle with a 5 mm border, a 10 mm bleed, a 25 mm tile edge, and the star seed,
the inner field has area 9,900 mm²; approximately 188.391 mm² is uncovered by
the generated tiles. This is a sample, not a bound on gaps in other layouts.

An earlier P1 decomposition working draft was not used as the substitution
specification. For its first pentagon substitution with parent edge length 100,
the central and one corner child pentagon overlap by approximately 3,698.225 square
units. Deduplicating tiles by center cannot remove that interior overlap. The
[Tilings Encyclopedia P1 entry](https://tilings.math.uni-bielefeld.de/substitution/penrose-pentagon-boat-star/)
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

#### P1 pentagon construction probe

A prior geometric probe explored one part of the P1 construction, but was
not itself a complete substitution rule. For a regular parent pentagon of edge length
`L`, centered at the origin with one vertex on the positive x-axis:

1. Let `φ = (1 + sqrt(5)) / 2` and child edge length `s = L / φ²`.
2. Place a regular pentagon of edge `s` at the origin, rotated 180 degrees
   relative to the parent.
3. Place five regular pentagons of edge `s`, oriented like the parent, at
   distance `s / tan(36°)` from the origin, at angles `0°, 72°, 144°, 216°,
   288°`.

For `L = 100`, a Shapely probe found no meaningful area outside the parent or
interior overlap among the six children (both below `1e-8` square units). The
parent area is approximately 17,204.774 square units, but the six pentagons
leave approximately 2,143.918 square units uncovered. This corrects the
overlapping placement in the working draft; it does not fill the gaps or
establish matching rules.

[Dave Computes' discussion of pentagonal Penrose tilings](https://davecomputes.blogspot.com/2018/01/dave-computes-how-to-draw-penrose-tiles.html)
describes a six-pentagon construction and distinguishes pentagons by their
edge-sharing neighbors. Its illustrations use a distorted grid. The implemented
rules instead use the labelled composition patches cited above.

The local six-pentagon probe alone did not establish a valid infinite P1 tiling.
The implemented composition additionally handles all six labelled types,
including children that extend across parent edges. Tests check adjacent
patches, matching labels, and repeated generations.

### Responsibilities and interface

- **Generator:** accept a requested coverage region, physical scale, and applicable
  pattern-specific options; produce tile geometry and tile-type identifiers, plus
  effective generation settings where relevant. Report invalid requests or inability
  to meet the generator's coverage requirements explicitly.
- **Shared layout:** select the generator, build the furniture shape, borders and
  bleed region, and translate generated tiles into the layout result. Keep general
  geometry utilities shared only when they are genuinely independent of pattern rules.
- **Presentation and export:** apply colors and write SVGs outside the generators.
  CLI and future UI code should use the same layout interface.

See the [proposed generator contract](pattern_generator_contract.md) for request,
result, coverage, and open design decisions. Do not require every future pattern to
use Penrose terminology, deflation, or the same configuration parameters. Static
selection is sufficient initially; plugin discovery is not required.

### Migration plan

1. Define and document the common request/result contract and coverage expectations,
   retaining room for pattern-specific options.
2. Establish focused regression checks for existing P1 and P3 behavior and the
   CLI/SVG contracts before changing their boundaries. Record known limitations rather
   than treating current output as proof of mathematical correctness.
3. Separate generator-specific logic from shared layout without intentionally changing
   existing behavior where it is valid. The old P1 placement algorithm has been
   replaced; its output and characterization counts were not requirements. Preserve existing entry points and
   configuration where compatible, and document intentional changes.
4. Continue validating the family-specific algorithms. Test tile geometry,
   matching rules, coverage, and edge cases
   against independently established mathematical expectations.
5. Add future pattern generators through the same general interface, expanding it
   only when a concrete pattern requires it.

### P3 provenance decision

The application now uses the P3 decomposition described above instead of the
upstream-derived engine. Its implementer had inspected the previous engine, so
this is not a formal clean-room implementation. The legacy engine and adapter have
been removed from the current tree but remain in repository history and previous
distributions. Their provenance and licensing obligations still apply.
Characterization tests for the old behavior are not independent mathematical
specifications; consult legal advice about attribution and licensing obligations.

## Local dashboard

The dashboard serves static assets on loopback with a per-process request token
and checks request origin and host. It binds to an automatically chosen port by
default. The browser debounces edits, serializes preview requests, and ignores
obsolete responses; the server serializes geometry generation. SVG/config
writes are separate explicit actions. Dashboard output folders must resolve
inside the working directory. Config saving preserves comments and unrelated
sections. The CLI remains independently usable.

Framework-neutral building blocks remain available:

- `ui.dashboard.DashboardState` wraps editable `LayoutSpec` values.
  `to_layout_spec()` validates and copies them, using width as diameter and
  height for a circle while retaining the stored height in the dashboard state.
  `with_units()` returns a converted copy, including borders, bleed, and the
  minimum edge. When the edge was implicit, conversion makes its original
  unit-specific default explicit so the physical design does not change.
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
