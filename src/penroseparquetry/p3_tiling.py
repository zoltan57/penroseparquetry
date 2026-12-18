"""Generate P3 rhombs using marked golden-triangle decomposition."""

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
TileKind = Literal["p3_thick", "p3_thin"]


@dataclass(frozen=True)
class _Rhomb:
    kind: TileKind
    apex: complex
    white: complex
    black: complex

    def opposite(self) -> complex:
        axis = self.black - self.white
        return self.white + ((self.apex - self.white) / axis).conjugate() * axis

    def vertices(self) -> tuple[complex, complex, complex, complex]:
        return self.white, self.apex, self.black, self.opposite()


def _seed(kind: str) -> list[_Rhomb]:
    if kind not in ("sun", "star"):
        raise ValueError(f"Unknown P3 seed kind: {kind}")
    tiles = []
    for index in range(5):
        first = cmath.exp(2j * math.pi * index / 5)
        second = cmath.exp(2j * math.pi * (index + 1) / 5)
        if kind == "sun":
            tiles.append(_Rhomb("p3_thick", first, first + second, 0j))
        else:
            tiles.append(_Rhomb("p3_thick", first, 0j, first + second))
    return tiles


def _decompose_half(tile: _Rhomb, apex: complex) -> tuple[_Rhomb, ...]:
    # Each step exchanges the vertex colors of the parent triangle.
    apex *= _PHI
    white = tile.white * _PHI
    black = tile.black * _PHI
    if tile.kind == "p3_thick":
        along_base = white + (black - white) / _PHI**2
        along_side = apex + (black - apex) / _PHI**2
        return (
            _Rhomb("p3_thick", along_base, apex, white),
            _Rhomb("p3_thick", along_side, black, along_base),
            _Rhomb("p3_thin", along_base, apex, along_side),
        )
    along_side = apex + (black - apex) / _PHI
    return (
        _Rhomb("p3_thick", along_side, apex, white),
        _Rhomb("p3_thin", white, black, along_side),
    )


def _tile_key(tile: _Rhomb) -> tuple[TileKind, tuple[tuple[float, float], ...]]:
    vertices = tuple(sorted((round(point.real, 7), round(point.imag, 7)) for point in tile.vertices()))
    return tile.kind, vertices


def _inflate(tiles: list[_Rhomb]) -> list[_Rhomb]:
    children: dict[tuple[TileKind, tuple[tuple[float, float], ...]], _Rhomb] = {}
    for tile in tiles:
        for apex in (tile.apex, tile.opposite()):
            for child in _decompose_half(tile, apex):
                key = _tile_key(child)
                previous = children.get(key)
                if previous is not None and (
                    abs(previous.white - child.white) > 1e-7
                    or abs(previous.black - child.black) > 1e-7
                ):
                    raise ValueError("P3 decomposition produced conflicting tile markings")
                children.setdefault(key, child)
                if len(children) > _MAX_TILES:
                    raise ValueError(
                        f"P3 requested generations require more than {_MAX_TILES} tiles; "
                        "increase min_tile_edge, reduce ngen, or reduce the layout size"
                    )
    return list(children.values())


def _polygons(tiles: list[_Rhomb], edge: float, rotation: complex) -> list[Polygon]:
    polygons = []
    for tile in tiles:
        points = (vertex * rotation * edge for vertex in tile.vertices())
        polygons.append(set_precision(Polygon([(point.real, point.imag) for point in points]), edge * _GRID))
    return polygons


def _validated_coverage(polygons: list[Polygon], edge: float) -> BaseGeometry:
    if any(polygon.is_empty or not polygon.is_valid for polygon in polygons):
        raise ValueError("P3 decomposition produced invalid tile geometry")
    coverage = unary_union(polygons)
    tolerance = max(edge * edge * 1e-8, coverage.area * 1e-10)
    if sum(polygon.area for polygon in polygons) - coverage.area > tolerance:
        raise ValueError("P3 decomposition produced overlapping tiles")
    return coverage


def generate_p3(
    min_edge: float,
    target_radius: float,
    ngen: int,
    seed_kind: str = "star",
    rotation_deg: float = 0.0,
) -> tuple[list[tuple[str, Polygon]], float, int]:
    """Generate whole P3 rhombs covering a disk centered at the origin."""
    if not math.isfinite(min_edge) or min_edge <= 0:
        raise ValueError("min_tile_edge must be finite and positive")
    if not math.isfinite(target_radius) or target_radius <= 0:
        raise ValueError("target_radius must be finite and positive")
    if not math.isfinite(rotation_deg):
        raise ValueError("rotation_deg must be finite")
    if not isinstance(ngen, int) or ngen < 0:
        raise ValueError("ngen must be a non-negative integer")
    if min_edge * _GRID == 0 or min_edge * min_edge == 0 or not math.isfinite(min_edge * min_edge):
        raise ValueError("P3 tile edge is outside the supported numeric range")

    tiles = _seed(seed_kind)
    radius = target_radius / math.cos(math.pi / 256)
    normalized_radius = radius / min_edge
    if not math.isfinite(normalized_radius):
        raise ValueError("P3 layout is outside the supported numeric range")

    generations = 0
    while True:
        coverage = _validated_coverage(_polygons(tiles, 1.0, 1 + 0j), 1.0)
        if not coverage.covers(_ORIGIN):
            raise ValueError("P3 decomposition has no covered area around the origin")
        inradius = coverage.boundary.distance(_ORIGIN)
        if inradius <= 0:
            raise ValueError("P3 decomposition has no covered area around the origin")
        if inradius >= normalized_radius or generations == ngen:
            break
        tiles = _inflate(tiles)
        generations += 1

    edge = min_edge * max(1.0, normalized_radius / inradius * (1 + 1e-8))
    if not math.isfinite(edge * edge):
        raise ValueError("P3 layout is outside the supported numeric range")
    rotation = cmath.exp(1j * math.radians(rotation_deg % 360))
    polygons = _polygons(tiles, edge, rotation)
    coverage = _validated_coverage(polygons, edge)
    target = _ORIGIN.buffer(radius, quad_segs=64)
    if target.difference(coverage).area > edge * edge * 1e-8:
        raise ValueError("P3 decomposition could not cover the requested region")
    return [(tile.kind, polygon) for tile, polygon in zip(tiles, polygons)], edge, generations
