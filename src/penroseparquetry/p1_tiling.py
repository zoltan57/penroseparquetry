"""Generate finite P1 patches using labelled composition rules.

generate_p1 requires non-null min_edge, target_radius, ngen, seed_kind,
rotation_deg, profiled, profile_kind, parabolic_intensity, and parabolic_apex.
Zero min_edge disables the minimum floor. Callers provide resolved values.
"""

from __future__ import annotations

import cmath
import math
from dataclasses import dataclass
from typing import Literal

from shapely import set_precision
from shapely.errors import GEOSException
from shapely.geometry import Point, Polygon
from shapely.geometry.base import BaseGeometry

from . import config as defaults
from .edge_profiles import PROFILE_KINDS, ProfileKind, profiled_edge as _profiled_edge
from .edge_profiles import validate_parabolic_apex, validate_parabolic_intensity
from .penrose_workflow import PenroseRequest, PenroseResult, grow_patch, validated_coverage

PentagonKind = Literal["p1_pentagon_a", "p1_pentagon_b", "p1_pentagon_c"]
TileKind = Literal[
    "p1_pentagon_a", "p1_pentagon_b", "p1_pentagon_c", "p1_star", "p1_boat", "p1_diamond"
]

PHI = (1 + math.sqrt(5)) / 2
_TURN = cmath.exp(2j * math.pi / 5)
_LABELS: dict[TileKind, tuple[str, ...]] = {
    "p1_pentagon_a": ("-0", "-0", "-0", "-0", "-0"),
    "p1_pentagon_b": ("-0", "-1", "+0", "-1", "-0"),
    "p1_pentagon_c": ("-1", "+0", "-2", "+0", "-1"),
    "p1_star": ("+1",) * 10,
    "p1_boat": ("+1", "+1", "+1", "+2", "+1", "+1", "+1"),
    "p1_diamond": ("+2", "+2", "+1", "+1"),
}
_PENTAGON = tuple(
    cmath.rect(1 / (2 * math.sin(math.pi / 5)), math.pi / 2 + i * 2 * math.pi / 5)
    for i in range(5)
)
_DIAMOND_TURN = cmath.exp(4j * math.pi / 5)
_DIAMOND = (0j, 1 + 0j, 1 + _DIAMOND_TURN, _DIAMOND_TURN)
_STAR_INNER_RADIUS = 1 / (2 * PHI * math.sin(math.pi / 5))
_STAR = tuple(
    cmath.rect(
        _STAR_INNER_RADIUS * (PHI**2 if i % 2 == 0 else 1),
        math.pi / 2 + i * math.pi / 5,
    )
    for i in range(10)
)
_BOAT = (
    _STAR[0],
    _STAR[1],
    _STAR[2],
    _STAR[2] + cmath.rect(1, -math.pi / 5),
    _STAR[2] + cmath.rect(1, -math.pi / 5) + 1,
    _STAR[8],
    _STAR[9],
)

_MAX_TILES = defaults.MAX_TILES
# Vertex checks use this tolerance relative to the tile edge.
_VERTEX_TOLERANCE = 1e-8
_CHILD_COUNTS = {
    "p1_pentagon_a": 6,
    "p1_pentagon_b": 7,
    "p1_pentagon_c": 8,
    "p1_star": 11,
    "p1_boat": 7,
    "p1_diamond": 3,
}


@dataclass(frozen=True)
class MarkedTile:
    tile_type: TileKind
    vertices: tuple[complex, ...]
    edge_labels: tuple[str, ...]


def _place_on_edge(
    vertices: tuple[complex, ...], index: int, start: complex, end: complex
) -> tuple[complex, ...]:
    anchor = vertices[index]
    factor = (end - start) / (vertices[(index + 1) % len(vertices)] - anchor)
    return tuple(start + (vertex - anchor) * factor for vertex in vertices)


def _tile(kind: TileKind, vertices: tuple[complex, ...]) -> MarkedTile:
    return MarkedTile(kind, vertices, _LABELS[kind])


def make_seed(kind: str, edge: float) -> MarkedTile:
    """Create a centered P1 star or pentagon seed."""
    if not math.isfinite(edge) or edge <= 0:
        raise ValueError("P1 seed edge length must be finite and positive")
    if kind == "star":
        return _tile("p1_star", tuple(vertex * edge for vertex in _STAR))
    if kind == "sun":
        return _tile("p1_pentagon_a", tuple(vertex * edge for vertex in _PENTAGON))
    raise ValueError(f"Unknown P1 seed kind: {kind}")


def _validate_shape(vertices: tuple[complex, ...], prototype: tuple[complex, ...], name: str) -> complex:
    if len(vertices) != len(prototype) or not all(
        math.isfinite(vertex.real) and math.isfinite(vertex.imag) for vertex in vertices
    ):
        raise ValueError(f"A P1 {name} requires {len(prototype)} finite vertices")
    edge = vertices[1] - vertices[0]
    length = abs(edge)
    if length == 0:
        raise ValueError(f"P1 {name} edge length must be positive")
    expected = _place_on_edge(prototype, 0, vertices[0], vertices[1])
    if any(abs(actual - wanted) > length * _VERTEX_TOLERANCE for actual, wanted in zip(vertices, expected)):
        raise ValueError(f"P1 {name} vertices must form a counterclockwise P1 {name}")
    return edge / (prototype[1] - prototype[0])


def _star_patch(star: tuple[complex, ...], valleys: tuple[int, ...]) -> tuple[MarkedTile, ...]:
    children = [_tile("p1_star", star)]
    for i in valleys:
        pentagon = _place_on_edge(_PENTAGON, 4, star[(i + 1) % 10], star[i])
        boat = _place_on_edge(_BOAT, 3, pentagon[3], pentagon[2])
        children.extend((_tile("p1_pentagon_c", pentagon), _tile("p1_boat", boat)))
    return tuple(children)


def decompose_pentagon(
    kind: PentagonKind, vertices: tuple[complex, ...]
) -> tuple[MarkedTile, ...]:
    """Return one P1 composition patch for a labelled regular pentagon.

    Vertices run counterclockwise, beginning at the vertex between the first
    and last edge labels. Child edges are shorter by a factor of phi squared.
    """
    if kind not in ("p1_pentagon_a", "p1_pentagon_b", "p1_pentagon_c"):
        raise ValueError(f"Unknown P1 pentagon kind: {kind}")
    if len(vertices) != 5 or not all(
        math.isfinite(vertex.real) and math.isfinite(vertex.imag) for vertex in vertices
    ):
        raise ValueError("A P1 pentagon requires five finite vertices")
    edge = vertices[1] - vertices[0]
    length = abs(edge)
    if length == 0:
        raise ValueError("P1 pentagon edge length must be positive")
    expected = [vertices[0], vertices[1]]
    for _ in range(3):
        edge *= _TURN
        expected.append(expected[-1] + edge)
    tolerance = length * _VERTEX_TOLERANCE
    if any(abs(actual - wanted) > tolerance for actual, wanted in zip(vertices, expected)):
        raise ValueError("P1 pentagon vertices must form a regular counterclockwise pentagon")

    center = sum(vertices) / 5
    inner = tuple(center - (vertex - center) / PHI**2 for vertex in vertices)
    outer = [
        _place_on_edge(_PENTAGON, 2, inner[(i + 1) % 5], inner[i])
        for i in range(5)
    ]

    diamond_gaps: set[int] = set()
    diamond_label = "+0" if kind != "p1_pentagon_a" else None
    if diamond_label is not None:
        for i in range(5):
            start, end = outer[i][0], outer[(i + 1) % 5][0]
            for j in range(5):
                if (
                    abs(start - vertices[j]) < tolerance
                    and abs(end - vertices[(j + 1) % 5]) < tolerance
                ):
                    if _LABELS[kind][j] == diamond_label:
                        diamond_gaps.add(i)
                    break
            else:
                raise ArithmeticError("P1 composition patch does not align with its parent")

    children = [_tile("p1_pentagon_a", inner)]
    neighbors = []
    for i in range(5):
        if i in diamond_gaps:
            neighbor_kind, edge_index = "p1_pentagon_c", 3
        elif (i - 1) % 5 in diamond_gaps:
            neighbor_kind, edge_index = "p1_pentagon_c", 1
        else:
            neighbor_kind, edge_index = "p1_pentagon_b", 2
        neighbor = _place_on_edge(_PENTAGON, edge_index, inner[(i + 1) % 5], inner[i])
        neighbors.append(neighbor)
        children.append(_tile(neighbor_kind, neighbor))

    for i in sorted(diamond_gaps):
        neighbor = neighbors[i]
        diamond = _place_on_edge(_DIAMOND, 1, neighbor[3], neighbor[2])
        children.append(_tile("p1_diamond", diamond))
    return tuple(children)


def decompose_star(vertices: tuple[complex, ...]) -> tuple[MarkedTile, ...]:
    """Return one P1 composition patch for a counterclockwise star."""
    _validate_shape(vertices, _STAR, "star")
    center = sum(vertices) / 10
    inner = tuple(center - (vertex - center) / PHI**2 for vertex in vertices)
    return _star_patch(inner, (1, 3, 5, 7, 9))


def decompose_boat(vertices: tuple[complex, ...]) -> tuple[MarkedTile, ...]:
    """Return one P1 composition patch for a counterclockwise boat."""
    factor = _validate_shape(vertices, _BOAT, "boat")
    center = vertices[0] - _BOAT[0] * factor
    star = tuple(center - vertex * factor / PHI**2 for vertex in _STAR)
    return _star_patch(star, (3, 5, 7))


def decompose_diamond(vertices: tuple[complex, ...]) -> tuple[MarkedTile, ...]:
    """Return one P1 composition patch for a counterclockwise diamond."""
    factor = _validate_shape(vertices, _DIAMOND, "diamond")
    center = vertices[0] + _STAR[8] * factor / PHI**2
    star = tuple(center - vertex * factor / PHI**2 for vertex in _STAR)
    return _star_patch(star, (7,))


def decompose(tile: MarkedTile) -> tuple[MarkedTile, ...]:
    """Decompose one marked P1 tile, retaining child matching labels."""
    if tile.tile_type not in _LABELS or tile.edge_labels != _LABELS[tile.tile_type]:
        raise ValueError("P1 tile has invalid matching labels")
    if tile.tile_type in ("p1_pentagon_a", "p1_pentagon_b", "p1_pentagon_c"):
        return decompose_pentagon(tile.tile_type, tile.vertices)
    if tile.tile_type == "p1_star":
        return decompose_star(tile.vertices)
    if tile.tile_type == "p1_boat":
        return decompose_boat(tile.vertices)
    return decompose_diamond(tile.vertices)


def _patch_polygons(
    patch: tuple[MarkedTile, ...],
    side: float,
    rotation: complex,
    profiled: bool,
    profile_kind: ProfileKind,
    parabolic_intensity: float,
    parabolic_apex: float,
) -> list[Polygon]:
    polygons = []
    for tile in patch:
        vertices = tile.vertices
        if profiled:
            vertices = tuple(
                point
                for index, start in enumerate(tile.vertices)
                for point in _profiled_edge(
                    start, tile.vertices[(index + 1) % len(tile.vertices)],
                    tile.edge_labels[index], profile_kind, parabolic_intensity, parabolic_apex,
                )[:-1]
            )
        polygon = Polygon([
            (point.real, point.imag)
            for point in (vertex * rotation for vertex in vertices)
        ])
        try:
            polygons.append(set_precision(polygon, side * defaults.COORDINATE_GRID_RATIO))
        except GEOSException as exc:
            if not profiled or profile_kind != "parabolic" or polygon.is_valid:
                raise
            raise ValueError(
                "Parabolic edges intersect; adjust the apex or move intensity toward 0%"
            ) from exc
    return polygons


def _refine_patch(patch: tuple[MarkedTile, ...]) -> tuple[MarkedTile, ...]:
    child_count = sum(_CHILD_COUNTS[tile.tile_type] for tile in patch)
    if child_count > _MAX_TILES:
        raise ValueError(
            f"P1 requested generations require more than {_MAX_TILES} tiles; "
            "increase min_tile_edge, reduce ngen, or reduce the layout size"
        )
    enlarged = (
        MarkedTile(tile.tile_type, tuple(vertex * PHI**2 for vertex in tile.vertices), tile.edge_labels)
        for tile in patch
    )
    return tuple(child for parent in enlarged for child in decompose(parent))


def _scale_patch_to_cover(
    tiles: tuple[MarkedTile, ...], coverage: BaseGeometry, radius: float, side: float,
) -> tuple[tuple[MarkedTile, ...], float]:
    if not coverage.covers(Point(0, 0)):
        raise ValueError("P1 decomposition could not cover the requested region")
    inradius = coverage.boundary.distance(Point(0, 0))
    if inradius <= 0:
        raise ValueError("P1 decomposition has no covered area around the origin")
    factor = radius / inradius * (1 + defaults.COVERAGE_SCALE_MARGIN)
    scaled_side = side * factor
    if not math.isfinite(factor) or not math.isfinite(scaled_side * scaled_side):
        raise ValueError("P1 layout is outside the supported numeric range")
    scaled_tiles = tuple(
        MarkedTile(tile.tile_type, tuple(vertex * factor for vertex in tile.vertices), tile.edge_labels)
        for tile in tiles
    )
    return scaled_tiles, scaled_side


def generate_p1(
    min_edge: float,
    target_radius: float,
    ngen: int,
    seed_kind: str,
    rotation_deg: float,
    *,
    profiled: bool,
    profile_kind: ProfileKind,
    parabolic_intensity: float,
    parabolic_apex: float,
) -> PenroseResult:
    """Generate whole P1 tiles covering a disk centered at the origin.

    The returned generation count is the number of phi-squared decomposition
    steps, capped when the minimum edge is reached. Polygon coordinates are
    rounded on the configured precision grid relative to the tile edge.
    """
    if any(value is None for value in (
        min_edge, target_radius, ngen, seed_kind, rotation_deg, profiled,
        profile_kind, parabolic_intensity, parabolic_apex,
    )):
        raise ValueError("generate_p1 arguments cannot be None")
    PenroseRequest(min_edge, target_radius, ngen, seed_kind, rotation_deg).validate()
    if profile_kind not in PROFILE_KINDS:
        raise ValueError(f"Unknown P1 edge profile: {profile_kind}")
    validate_parabolic_intensity(parabolic_intensity)
    validate_parabolic_apex(parabolic_apex)

    has_min_edge = min_edge > 0
    side = min_edge if has_min_edge else 1.0
    grid = side * defaults.COORDINATE_GRID_RATIO
    if grid == 0 or not math.isfinite(side * side):
        raise ValueError("P1 tile edge is outside the supported numeric range")
    tiles = (make_seed(seed_kind, side),)
    rotation = cmath.exp(1j * math.radians(rotation_deg % 360))

    # Circumscribe the requested disk rather than inscribing it with chords.
    quad_segments = defaults.COVERAGE_QUAD_SEGMENTS
    radius = target_radius / math.cos(math.pi / (4 * quad_segments))
    if not math.isfinite(radius):
        raise ValueError("target_radius is outside the supported numeric range")
    target = Point(0, 0).buffer(radius, quad_segs=quad_segments)

    def assess(patch: tuple[MarkedTile, ...]) -> tuple[bool, tuple[list[Polygon], BaseGeometry]]:
        polygons = _patch_polygons(
            patch, side, rotation, profiled, profile_kind, parabolic_intensity, parabolic_apex,
        )
        coverage = validated_coverage(polygons, side, "P1")
        return has_min_edge and target.difference(coverage).area <= side * side * defaults.COVERAGE_AREA_TOLERANCE, (polygons, coverage)

    tiles, (polygons, coverage), generations = grow_patch(tiles, ngen, assess, _refine_patch)
    if not has_min_edge or target.difference(coverage).area > side * side * defaults.COVERAGE_AREA_TOLERANCE:
        tiles, side = _scale_patch_to_cover(tiles, coverage, radius, side)
        _, (polygons, coverage) = assess(tiles)
        if target.difference(coverage).area > side * side * defaults.COVERAGE_AREA_TOLERANCE:
            raise ValueError("P1 decomposition could not cover the requested region")
    return [(tile.tile_type, poly) for tile, poly in zip(tiles, polygons)], side, generations
