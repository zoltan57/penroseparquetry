"""Generate P3 rhombs using marked golden-triangle decomposition."""

from __future__ import annotations

import cmath
import math
from dataclasses import dataclass
from typing import Literal

from shapely import set_precision
from shapely.errors import GEOSException
from shapely.geometry import Polygon

from .edge_profiles import (
    PROFILE_KINDS, ProfileKind, profiled_edge, validate_parabolic_apex, validate_parabolic_intensity,
)
from .penrose_workflow import PenroseRequest, generate_half_tile_patch


_PHI = (1 + math.sqrt(5)) / 2
_MAX_TILES = 20_000
_GRID = 1e-9
_PARABOLIC_SEGMENTS = 32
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


def _reverse_edge(tile: _Rhomb, index: int) -> bool:
    return (
        index == 3
        or (index == 1 and tile.kind == "p3_thick")
        or (index == 2 and tile.kind == "p3_thin")
    )


def _parabolic_edges(
    tile: _Rhomb, edge: float, rotation: complex
) -> tuple[tuple[complex, ...], ...]:
    vertices = tile.vertices()
    result = []
    for index, (start, end) in enumerate(zip(vertices, vertices[1:] + vertices[:1])):
        reverse = _reverse_edge(tile, index)
        a, b = (end, start) if reverse else (start, end)
        # Direct each curve by its vertex colors or matching arrow.
        control = (a + b) / 2 + 1j * (b - a) * (0.08 if index in (0, 3) else 0.12)
        points = tuple(
            ((1 - t) ** 2 * a + 2 * (1 - t) * t * control + t**2 * b) * rotation * edge
            for t in (step / _PARABOLIC_SEGMENTS for step in range(_PARABOLIC_SEGMENTS + 1))
        )
        result.append(tuple(reversed(points)) if reverse else points)
    return tuple(result)


def _parabolic_polygons(tiles: list[_Rhomb], edge: float, rotation: complex) -> list[Polygon]:
    polygons = []
    for tile in tiles:
        points = [
            point
            for curve in _parabolic_edges(tile, edge, rotation)
            for point in curve[:-1]
        ]
        polygons.append(set_precision(Polygon([(p.real, p.imag) for p in points]), edge * _GRID))
    return polygons


def _profiled_edges(
    tile: _Rhomb, edge: float, rotation: complex, profile_kind: ProfileKind,
    parabolic_intensity: float = 100.0,
    parabolic_apex: float = 30.0,
) -> tuple[tuple[complex, ...], ...]:
    vertices = tile.vertices()
    result = []
    for index, start in enumerate(vertices):
        end = vertices[(index + 1) % 4]
        reverse = _reverse_edge(tile, index)
        label = ("-" if reverse else "+") + ("0" if index in (0, 3) else "1")
        points = profiled_edge(start, end, label, profile_kind, parabolic_intensity, parabolic_apex)
        result.append(tuple(point * rotation * edge for point in points))
    return tuple(result)


def _profiled_polygons(
    tiles: list[_Rhomb], edge: float, rotation: complex, profile_kind: ProfileKind,
    parabolic_intensity: float,
    parabolic_apex: float,
) -> list[Polygon]:
    polygons = []
    for tile in tiles:
        points = [
            point for curve in _profiled_edges(
                tile, edge, rotation, profile_kind, parabolic_intensity, parabolic_apex
            )
            for point in curve[:-1]
        ]
        polygon = Polygon([(p.real, p.imag) for p in points])
        try:
            polygons.append(set_precision(polygon, edge * _GRID))
        except GEOSException as exc:
            if profile_kind != "parabolic" or polygon.is_valid:
                raise
            raise ValueError(
                "Parabolic edges intersect; adjust the apex or move intensity toward 0%"
            ) from exc
    return polygons


def generate_p3(
    min_edge: float,
    target_radius: float,
    ngen: int,
    seed_kind: str = "star",
    rotation_deg: float = 0.0,
    *,
    parabolic: bool = False,
    profile_kind: ProfileKind | None = None,
    parabolic_intensity: float = 100.0,
    parabolic_apex: float = 30.0,
) -> tuple[list[tuple[str, Polygon]], float, int]:
    """Generate whole P3 tiles covering a disk centered at the origin."""
    if profile_kind is not None and profile_kind not in PROFILE_KINDS:
        raise ValueError(f"Unknown edge profile: {profile_kind}")
    validate_parabolic_intensity(parabolic_intensity)
    validate_parabolic_apex(parabolic_apex)
    if parabolic and profile_kind is not None:
        raise ValueError("Choose only one P3 edge profile")

    def polygons_for(tiles: list[_Rhomb], edge: float, rotation: complex) -> list[Polygon]:
        if profile_kind is not None:
            return _profiled_polygons(tiles, edge, rotation, profile_kind, parabolic_intensity, parabolic_apex)
        return _parabolic_polygons(tiles, edge, rotation) if parabolic else _polygons(tiles, edge, rotation)

    return generate_half_tile_patch(
        PenroseRequest(min_edge, target_radius, ngen, seed_kind, rotation_deg),
        "P3", _seed, _inflate, polygons_for,
        lambda tile: tile.kind,
    )
