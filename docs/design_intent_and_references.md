# Design Intent and References

## Project goal

Create an application that generates parquetry veneer patterns from Penrose tile families (P1, P2, P3) for furniture surfaces such as table tops, drawer fronts, and cabinet doors.

## Initial feature intent

Version 1 intent includes:

1. Modular Python architecture.
2. Shape definition for circle, oval, and rectangle targets.
3. One or more configurable border bands around the outer shape.
4. Selection of Penrose tiling family for the inner field.
5. Tile-density control through family-appropriate deflation/decomposition behavior.
6. Family-specific tile vocabularies:
   - P1: pentagons, stars, boats, diamonds
   - P2: kite/dart family forms
   - P3: thin and thick rhombs
7. Minimum line-segment length/edge controls for practical parquetry construction.
8. Full-range color selection with curated interior-style palettes.

## Future direction

Potential future work:

- Additional outer shapes (for example pentagons, hexagons, octagons).
- Advanced edge/face geometry (curved/parabolic variants and other custom forms).
- Expanded material/color workflows (for example veneer-sample-driven palettes).
- Do not expand dashboard UI features in V1; keep existing
  `penroseparquetry-ui` smoke tests intact.
- Independent generators for additional aperiodic tilings and other parquetry
  patterns, following the [planned architecture](architecture.md#planned-pattern-generator-architecture).

## Fabrication status

The application is an exploratory and fabrication-preparation tool, not a
certified machining or fabrication system. Profiled edges, finite substitution
checks, and numerical coverage/overlap tolerances do not prove global tiling
correctness or eliminate physical-fit risks. Inspect output, account for tool
width and material tolerances, and verify dimensions before cutting.

## Penrose and geometry references

- https://en.wikipedia.org/wiki/Penrose_tiling
- https://scipython.com/blog/penrose-tiling-1/
- https://scipython.com/blog/penrose-tiling-2/
- https://tilings.math.uni-bielefeld.de/substitution/penrose-pentagon-boat-star/
- https://preshing.com/20110831/penrose-tiling-explained/

## Related project references

- https://github.com/xnx/penrose
- https://github.com/sarahmarshy/PenroseGenerator
- https://github.com/samm00/penrose
- https://github.com/chrisreade/PenroseKiteDart
- https://github.com/byewokko/penrose

## Working generator references

- https://www.designcoding.net/penrose-tiling-generator/
- https://scollins.net/Penrose/
- https://geopatternlab.com/tools/penrose
