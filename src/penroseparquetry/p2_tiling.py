"""Generate P2 kites and darts from their marked triangular halves."""

from __future__ import annotations

import cmath
import math
from dataclasses import dataclass
from typing import Literal

from shapely import set_precision
from shapely.geometry import Polygon

from .penrose_workflow import PenroseRequest, generate_half_tile_patch


_PHI = (1 + math.sqrt(5)) / 2
_MAX_TILES = 20_000
_GRID = 1e-9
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
    return generate_half_tile_patch(
        PenroseRequest(min_edge, target_radius, ngen, seed_kind, rotation_deg),
        "P2", _seed, _inflate, _polygons, lambda tile: tile.kind,
    )
