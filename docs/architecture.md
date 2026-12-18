# Architecture

## Runtime shape

Current runtime is CLI-first:

1. `penroseparquetry.cli` reads config + CLI overrides through the package entrypoint.
2. `LayoutSpec` is assembled as the typed input contract.
3. `build_layout` generates geometry and tiled pieces.
4. SVG writer functions produce output artifacts.

## Module responsibilities

- `src/penroseparquetry/layout.py`
  - core layout data models (`LayoutSpec`, `LayoutResult`, `TilePiece`)
  - shape and border construction
  - tile generation orchestration (P1/P2/P3)
  - SVG writing
- `src/penroseparquetry/penrose.py`
  - P3 Robinson-triangle deflation engine and tiling mechanics
- `src/penroseparquetry/p3_legacy.py`
  - P3-specific adapter around the existing engine; not an independent replacement
- `src/penroseparquetry/p1_tiling.py`
  - P1 patch generation, rotation, and coverage and overlap checks
- `src/penroseparquetry/p1_decomposition.py`
  - labelled P1 prototile composition patches and decomposition
- `src/penroseparquetry/p2_tiling.py`
  - independent P2 kite-and-dart decomposition, rotation, and geometry checks
- `src/penroseparquetry/cli.py`
  - user-facing CLI boundary and config handling
## Boundary rules

1. Core geometry modules must not depend on UI frameworks.
2. CLI/module boundary handles user input normalization and error display.
3. Future UI should call core layout/generation APIs rather than duplicating algorithms.

## Planned pattern-generator architecture

The following is a design direction, not a description of the current implementation.
Treat P1, P2, and P3 as independent pattern generators, with room for other aperiodic
tilings and parquetry patterns. A generator owns its tile definitions, construction
rules, validation, and any family-specific deflation methods; it does not depend on
another generator's algorithms. P1 uses labelled decomposition; P2 uses its own
triangular half-tiles. P3 currently uses the upstream-derived code in
`src/penroseparquetry/penrose.py`.

### P2 decomposition

The P2 generator uses kite and dart geometry and triangular decomposition from
Grünbaum and Shephard, *Tilings and Patterns*, section 10.3, figures 10.3.10,
10.3.14 and 10.3.19. Each φ-scale step subdivides triangular halves, completes
children across their symmetry axes, and deduplicates shared tiles. It starts
from a centered five-kite sun or five-dart star. Geometry tests check side
ratios, areas, shared vertex colors, edge-to-edge joins, coverage, and overlap.
P2 is independent of the P1 and existing P3 generators and is experimental.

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
4. Develop and validate family-specific algorithms independently: continue P1
   and P2 validation, and develop a P3 implementation consistent with the chosen
   licensing approach. Test tile geometry, matching rules, coverage, and edge cases
   against independently established mathematical expectations.
5. Add future pattern generators through the same general interface, expanding it
   only when a concrete pattern requires it.

### P3 provenance decision

The chosen direction is to replace the upstream-derived P3 implementation with an
independently developed one. This is planned work; the current implementation remains
in use. The assistant that inspected the existing implementation cannot be treated as
an unexposed clean-room implementer.

Before replacement, identify appropriately licensed independent mathematical sources,
establish a neutral specification, and arrange an implementer who has not inspected
the upstream implementation. Keep provenance records and review the independence of
specifications and tests, including any derived from existing behavior; consult legal
advice on the process and licensing. Characterization tests for the existing behavior
are useful for migration but are not automatically clean-room specifications.

Moving or renaming existing code does not change its license, and deleting it from
the current tree does not remove previously published copies. Resolve attribution
and licensing obligations for existing distributions separately.

## Future UI direction

Planned UI should layer on top of existing core contracts:

- collect and validate user inputs
- call `LayoutSpec` + `build_layout`
- expose generated SVG artifacts and summaries
