# Proposed Pattern Generator Contract

This is a design proposal, not an implemented API. Its purpose is to let layout,
the CLI, and a future UI use independent generators for P1, P2, P3, and other
parquetry patterns.

## Boundary

A generator creates pattern geometry. Shared layout constructs the furniture
shape and borders, requests a pattern for the bleed region, assigns colors, and
prepares results for SVG export. Generators do not write files, render UI, or
call one another's pattern algorithms. General geometry utilities may be shared.

Selection should initially be explicit in application code. A plugin discovery
system is not required.

## Request

The proposed request contains:

| Input | Meaning |
| --- | --- |
| Coverage region | The region the pattern must cover, including any desired bleed. |
| Units and coordinates | A single physical unit and coordinate system shared by the region and returned geometry. |
| Pattern options | Validated, generator-specific settings, including scale and orientation where applicable. |

Layout determines the coverage region and passes it to the selected generator.
Each generator defines the meaning and limits of its own options. For example,
deflation count may be meaningful for a Penrose generator but not for another
parquetry pattern. Do not require a seed, tile edge, or generation count in the
common interface unless it applies to all supported patterns.

## Result

A successful result contains:

- Whole tile geometries and a stable, generator-specific tile-type identifier for
  each tile. Boundary tiles may extend beyond the requested region; layout decides
  how to use them for trim and export.
- Effective settings or measurements when needed to explain the generated result.
  Their meaning belongs to the generator; a placement count is not a deflation count.

Geometry must be valid, non-empty, and expressed in the request's units and
coordinates. A successful result must cover the requested region without unintended
gaps or overlapping tile interiors, subject to a documented numerical tolerance.
Patterns that intentionally overlap require an explicit future contract rather than
silently weakening this rule.

Generators must report invalid inputs, numerical failures, or inability to meet
coverage requirements as errors, not successful partial patterns. They must not
silently repair geometry if that would change the intended pattern.

## Decisions before implementation

- Choose geometry types, coordinate origin and orientation, and numerical tolerances;
  document how tolerances scale with physical units.
- Define typed per-generator options, effective settings, and error types without
  forcing unrelated patterns into a common set of parameters.
- Decide how the layout layer validates coverage and tile overlap without excessive
  cost, and how to handle shapes with holes or disconnected regions.
- Define family-specific mathematical correctness checks using independently
  established sources. Repeatability checks alone do not prove a valid tiling.

## Compatibility and migration

First characterize current P1 and P3 output, CLI behavior, and SVG output separately
from mathematical correctness. Then introduce the boundary around existing behavior,
preserving public entry points and configuration unless a change is agreed and
documented. P1 now uses labelled P1 decomposition and checks coverage and
overlap; P2 has an independent experimental kite-and-dart generator with
coverage and overlap checks. Existing generators do not yet promise all
the proposed coverage and error guarantees above.

The current characterization suite runs with
`uv run python -m unittest discover -s tests -v`. It records existing output for
the migration and is not an independent mathematical or clean-room specification.

The intended P3 replacement is independent of the existing upstream-derived
implementation. See the [P3 provenance decision](architecture.md#p3-provenance-decision)
before preparing specifications, tests, or code for that replacement.
