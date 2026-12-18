"""Generate finite P1 patches using labelled composition rules."""

from __future__ import annotations

import cmath
import math

from shapely import set_precision
from shapely.geometry import Point, Polygon
from shapely.ops import unary_union

from .p1_decomposition import PHI, MarkedTile, decompose, make_seed

_MAX_TILES = 20_000
_CHILD_COUNTS = {
    "pentagon_a": 6,
    "pentagon_b": 7,
    "pentagon_c": 8,
    "star": 11,
    "boat": 7,
    "diamond": 3,
}


def generate_p1(
    min_edge: float,
    target_radius: float,
    ngen: int,
    seed_kind: str = "star",
    rotation_deg: float = 0.0,
) -> tuple[list[tuple[str, Polygon]], float, int]:
    """Generate whole P1 tiles covering a disk centered at the origin.

    The returned generation count is the number of phi-squared decomposition
    steps, capped when the minimum edge is reached. Polygon coordinates are
    rounded on a grid of 1e-9 times the tile edge.
    """
    if not math.isfinite(min_edge) or min_edge <= 0:
        raise ValueError("min_tile_edge must be finite and positive")
    if not math.isfinite(target_radius) or target_radius <= 0:
        raise ValueError("target_radius must be finite and positive")
    if not math.isfinite(rotation_deg):
        raise ValueError("rotation_deg must be finite")
    if not isinstance(ngen, int) or ngen < 0:
        raise ValueError("ngen must be a non-negative integer")

    side = min_edge
    grid = side * 1e-9
    if grid == 0 or not math.isfinite(side * side):
        raise ValueError("P1 tile edge is outside the supported numeric range")
    tiles = (make_seed(seed_kind, side),)
    rotation = cmath.exp(1j * math.radians(rotation_deg % 360))

    # Circumscribe the requested disk rather than inscribing it with chords.
    quad_segments = 64
    radius = target_radius / math.cos(math.pi / (4 * quad_segments))
    if not math.isfinite(radius):
        raise ValueError("target_radius is outside the supported numeric range")
    target = Point(0, 0).buffer(radius, quad_segs=quad_segments)
    generations = 0
    scaled_to_target = False

    while True:
        polygons = [
            set_precision(
                Polygon([
                    (point.real, point.imag)
                    for point in (vertex * rotation for vertex in tile.vertices)
                ]),
                grid,
            )
            for tile in tiles
        ]
        if any(poly.is_empty or not poly.is_valid for poly in polygons):
            raise ValueError("P1 decomposition produced invalid tile geometry")
        coverage = unary_union(polygons)
        tolerance = max(side * side * 1e-8, coverage.area * 1e-10)
        if sum(poly.area for poly in polygons) - coverage.area > tolerance:
            raise ValueError("P1 decomposition produced overlapping tiles")
        if target.difference(coverage).area <= side * side * 1e-8:
            return [(tile.tile_type, poly) for tile, poly in zip(tiles, polygons)], side, generations

        if generations == ngen:
            if scaled_to_target or not coverage.covers(Point(0, 0)):
                raise ValueError("P1 decomposition could not cover the requested region")
            inradius = coverage.boundary.distance(Point(0, 0))
            if inradius <= 0:
                raise ValueError("P1 decomposition has no covered area around the origin")
            factor = radius / inradius * (1 + 1e-8)
            scaled_side = side * factor
            if not math.isfinite(factor) or not math.isfinite(scaled_side * scaled_side):
                raise ValueError("P1 layout is outside the supported numeric range")
            side = scaled_side
            grid = side * 1e-9
            tiles = tuple(
                MarkedTile(tile.tile_type, tuple(vertex * factor for vertex in tile.vertices), tile.edge_labels)
                for tile in tiles
            )
            scaled_to_target = True
            continue

        child_count = sum(_CHILD_COUNTS[tile.tile_type] for tile in tiles)
        if child_count > _MAX_TILES:
            raise ValueError(
                f"P1 requested generations require more than {_MAX_TILES} tiles; "
                "increase min_tile_edge, reduce ngen, or reduce the layout size"
            )
        enlarged = (
            MarkedTile(tile.tile_type, tuple(vertex * PHI**2 for vertex in tile.vertices), tile.edge_labels)
            for tile in tiles
        )
        tiles = tuple(child for parent in enlarged for child in decompose(parent))
        generations += 1
