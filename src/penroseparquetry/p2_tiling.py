"""Generate P2 kites and darts from their marked triangular halves.

generate_p2 requires min_edge, target_radius, ngen, seed_kind, rotation_deg,
profile_kind, parabolic_intensity, and parabolic_apex. Only profile_kind may
be None (straight edges); all other arguments must be non-null. Zero min_edge
disables the minimum floor. Callers provide resolved values.
"""

from __future__ import annotations

import cmath
import math
from dataclasses import dataclass
from typing import Literal

from shapely import set_precision
from shapely.errors import GEOSException
from shapely.geometry import Polygon

from . import config as defaults
from .edge_profiles import (
    PROFILE_KINDS, ProfileKind, profiled_edge, validate_parabolic_apex, validate_parabolic_intensity,
)
from .penrose_workflow import PenroseRequest, generate_half_tile_patch


_PHI = (1 + math.sqrt(5)) / 2
_MAX_TILES = defaults.MAX_TILES
_GRID = defaults.COORDINATE_GRID_RATIO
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
    vertices = tuple(sorted(
        (round(point.real, defaults.TILE_KEY_DECIMALS), round(point.imag, defaults.TILE_KEY_DECIMALS))
        for point in tile.vertices()
    ))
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
                        f"P2 requested generations require more than {_MAX_TILES} tiles; "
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


def _profiled_edges(
    tile: _Tile, edge: float, rotation: complex, profile_kind: ProfileKind,
    parabolic_intensity: float,
    parabolic_apex: float,
) -> tuple[tuple[complex, ...], ...]:
    vertices = tile.vertices()
    result = []
    for index, start in enumerate(vertices):
        end = vertices[(index + 1) % 4]
        # Direct each edge from the green-marked vertex and distinguish its length.
        is_axis = index in (0, 2)
        green_start = is_axis == (tile.kind == "p2_kite")
        is_long = (index in (0, 3)) == (tile.kind == "p2_kite")
        label = ("+" if green_start else "-") + ("1" if is_long else "0")
        points = profiled_edge(start, end, label, profile_kind, parabolic_intensity, parabolic_apex)
        result.append(tuple(point * rotation * edge for point in points))
    return tuple(result)


def _profiled_polygons(
    tiles: list[_Tile], edge: float, rotation: complex, profile_kind: ProfileKind,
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


def generate_p2(
    min_edge: float,
    target_radius: float,
    ngen: int,
    seed_kind: str,
    rotation_deg: float,
    *,
    profile_kind: ProfileKind | None,
    parabolic_intensity: float,
    parabolic_apex: float,
) -> tuple[list[tuple[str, Polygon]], float, int]:
    """Generate whole kites and darts covering a disk centered at the origin.

    The edge is the shorter side of each tile. Each generation applies a
    phi-scale P2 decomposition and completes boundary half-tiles.
    """
    if any(value is None for value in (
        min_edge, target_radius, ngen, seed_kind, rotation_deg,
        parabolic_intensity, parabolic_apex,
    )):
        raise ValueError("generate_p2 arguments cannot be None except profile_kind")
    if profile_kind is not None and profile_kind not in PROFILE_KINDS:
        raise ValueError(f"Unknown edge profile: {profile_kind}")
    validate_parabolic_intensity(parabolic_intensity)
    validate_parabolic_apex(parabolic_apex)

    def polygons_for(tiles: list[_Tile], edge: float, rotation: complex) -> list[Polygon]:
        if profile_kind is None:
            return _polygons(tiles, edge, rotation)
        return _profiled_polygons(tiles, edge, rotation, profile_kind, parabolic_intensity, parabolic_apex)

    return generate_half_tile_patch(
        PenroseRequest(min_edge, target_radius, ngen, seed_kind, rotation_deg),
        "P2", _seed, _inflate, polygons_for, lambda tile: tile.kind,
    )
