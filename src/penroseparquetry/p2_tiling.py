"""Generate P2 kites and darts from their marked triangular halves."""

from __future__ import annotations

import cmath
import math
from dataclasses import dataclass
from typing import Literal

from shapely import set_precision
from shapely.geometry import Point, Polygon
from shapely.geometry.base import BaseGeometry
from shapely.ops import unary_union


_PHI = (1 + math.sqrt(5)) / 2
_MAX_TILES = 20_000
_GRID = 1e-9
_ORIGIN = Point(0, 0)
TileKind = Literal["p2_kite", "p2_dart"]


@dataclass(frozen=True)
class _Tile:
    kind: TileKind
    axis_start: complex
    axis_end: complex
    wing: complex

    def vertices(self) -> tuple[complex, complex, complex, complex]:
        axis = self.axis_end - self.axis_start
        opposite = self.axis_start + ((self.wing - self.axis_start) / axis).conjugate() * axis
        return self.axis_start, self.wing, self.axis_end, opposite


def _seed(kind: str) -> list[_Tile]:
    if kind not in ("sun", "star"):
        raise ValueError(f"Unknown P2 seed kind: {kind}")
    tiles = []
    for index in range(5):
        direction = cmath.exp(index * 2j * math.pi / 5)
        wing = _PHI * direction * cmath.exp(1j * math.pi / 5)
        if kind == "sun":
            tiles.append(_Tile("p2_kite", 0j, _PHI * direction, wing))
        else:
            tiles.append(_Tile("p2_dart", direction, 0j, wing))
    return tiles


def _decompose_half(tile: _Tile, wing: complex) -> tuple[_Tile, ...]:
    """Split an inflated half-tile; each child is completed across its axis."""
    a, b = tile.axis_start * _PHI, tile.axis_end * _PHI
    c = wing * _PHI
    if tile.kind == "p2_kite":
        along_axis = a + (b - a) / _PHI
        along_side = a + (c - a) / _PHI**2
        return (
            _Tile("p2_kite", c, along_axis, b),
            _Tile("p2_kite", c, along_axis, along_side),
            _Tile("p2_dart", along_side, a, along_axis),
        )
    along_base = b + (c - b) / _PHI
    return (
        _Tile("p2_kite", b, a, along_base),
        _Tile("p2_dart", along_base, c, a),
    )


def _tile_key(tile: _Tile) -> tuple[TileKind, tuple[tuple[float, float], ...]]:
    """Identify completed tiles shared by adjacent half-tile patches."""
    vertices = tuple(sorted((round(point.real, 7), round(point.imag, 7)) for point in tile.vertices()))
    return tile.kind, vertices


def _inflate(tiles: list[_Tile]) -> list[_Tile]:
    children: dict[tuple[TileKind, tuple[tuple[float, float], ...]], _Tile] = {}
    for tile in tiles:
        _, wing, _, opposite = tile.vertices()
        for half in (wing, opposite):
            for child in _decompose_half(tile, half):
                children.setdefault(_tile_key(child), child)
                if len(children) > _MAX_TILES:
                    raise ValueError(
                        "P2 requested generations require more than 20000 tiles; "
                        "increase min_tile_edge, reduce ngen, or reduce the layout size"
                    )
    return list(children.values())


def _polygons(tiles: list[_Tile], edge: float, rotation: complex) -> list[Polygon]:
    grid = edge * _GRID
    polygons = []
    for tile in tiles:
        points = (vertex * rotation * edge for vertex in tile.vertices())
        polygons.append(set_precision(Polygon([(point.real, point.imag) for point in points]), grid))
    return polygons


def _validated_coverage(polygons: list[Polygon], edge: float) -> BaseGeometry:
    if any(polygon.is_empty or not polygon.is_valid for polygon in polygons):
        raise ValueError("P2 decomposition produced invalid tile geometry")
    coverage = unary_union(polygons)
    tolerance = max(edge * edge * 1e-8, coverage.area * 1e-10)
    if sum(polygon.area for polygon in polygons) - coverage.area > tolerance:
        raise ValueError("P2 decomposition produced overlapping tiles")
    return coverage


def generate_p2(
    min_edge: float,
    target_radius: float,
    ngen: int,
    seed_kind: str = "star",
    rotation_deg: float = 0.0,
) -> tuple[list[tuple[str, Polygon]], float, int]:
    """Generate whole kites and darts covering a disk centered at the origin.

    The edge is the shorter side of each tile. Each generation applies a
    phi-scale P2 decomposition and completes boundary half-tiles.
    """
    if not math.isfinite(min_edge) or min_edge <= 0:
        raise ValueError("min_tile_edge must be finite and positive")
    if not math.isfinite(target_radius) or target_radius <= 0:
        raise ValueError("target_radius must be finite and positive")
    if not math.isfinite(rotation_deg):
        raise ValueError("rotation_deg must be finite")
    if not isinstance(ngen, int) or ngen < 0:
        raise ValueError("ngen must be a non-negative integer")
    if min_edge * _GRID == 0 or min_edge * min_edge == 0 or not math.isfinite(min_edge * min_edge):
        raise ValueError("P2 tile edge is outside the supported numeric range")

    tiles = _seed(seed_kind)
    radius = target_radius / math.cos(math.pi / 256)
    normalized_radius = radius / min_edge
    if not math.isfinite(normalized_radius):
        raise ValueError("P2 layout is outside the supported numeric range")

    generations = 0
    while True:
        coverage = _validated_coverage(_polygons(tiles, 1.0, 1 + 0j), 1.0)
        if not coverage.covers(_ORIGIN):
            raise ValueError("P2 decomposition has no covered area around the origin")
        inradius = coverage.boundary.distance(_ORIGIN)
        if inradius <= 0:
            raise ValueError("P2 decomposition has no covered area around the origin")
        if inradius >= normalized_radius or generations == ngen:
            break
        tiles = _inflate(tiles)
        generations += 1

    edge = min_edge * max(1.0, normalized_radius / inradius * (1 + 1e-8))
    if not math.isfinite(edge * edge):
        raise ValueError("P2 layout is outside the supported numeric range")
    rotation = cmath.exp(1j * math.radians(rotation_deg % 360))
    polygons = _polygons(tiles, edge, rotation)
    coverage = _validated_coverage(polygons, edge)
    target = _ORIGIN.buffer(radius, quad_segs=64)
    if target.difference(coverage).area > edge * edge * 1e-8:
        raise ValueError("P2 decomposition could not cover the requested region")
    return [(tile.kind, polygon) for tile, polygon in zip(tiles, polygons)], edge, generations
