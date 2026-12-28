"""Shared workflow for the three Penrose patch generators."""

from __future__ import annotations

import cmath
import math
from collections.abc import Callable
from dataclasses import dataclass
from typing import TypeVar

from shapely.geometry import Point, Polygon
from shapely.geometry.base import BaseGeometry
from shapely.ops import unary_union

from . import config as defaults

_Tile = TypeVar("_Tile")
_Assessment = TypeVar("_Assessment")
_ORIGIN = Point(0, 0)
_GRID = defaults.COORDINATE_GRID_RATIO


@dataclass(frozen=True)
class PenroseRequest:
    min_edge: float
    target_radius: float
    ngen: int
    seed_kind: str
    rotation_deg: float

    def validate(self) -> None:
        if not math.isfinite(self.min_edge) or self.min_edge < 0:
            raise ValueError("min_tile_edge must be finite and non-negative")
        if not math.isfinite(self.target_radius) or self.target_radius <= 0:
            raise ValueError("target_radius must be finite and positive")
        if not math.isfinite(self.rotation_deg):
            raise ValueError("rotation_deg must be finite")
        if not isinstance(self.ngen, int) or self.ngen < 0:
            raise ValueError("ngen must be a non-negative integer")


type PenroseResult = tuple[list[tuple[str, Polygon]], float, int]


def validated_coverage(polygons: list[Polygon], edge: float, family: str) -> BaseGeometry:
    if any(polygon.is_empty or not polygon.is_valid for polygon in polygons):
        raise ValueError(f"{family} decomposition produced invalid tile geometry")
    coverage = unary_union(polygons)
    tolerance = max(
        edge * edge * defaults.COVERAGE_AREA_TOLERANCE,
        coverage.area * defaults.OVERLAP_AREA_TOLERANCE,
    )
    if sum(polygon.area for polygon in polygons) - coverage.area > tolerance:
        raise ValueError(f"{family} decomposition produced overlapping tiles")
    return coverage


def grow_patch(
    tiles: _Tile,
    ngen: int,
    assess: Callable[[_Tile], tuple[bool, _Assessment]],
    decompose: Callable[[_Tile], _Tile],
) -> tuple[_Tile, _Assessment, int]:
    max_generations = ngen
    generations = 0
    while True:
        ready, assessment = assess(tiles)
        if ready or generations >= max_generations:
            return tiles, assessment, generations
        tiles = decompose(tiles)
        generations += 1


def generate_half_tile_patch(
    request: PenroseRequest,
    family: str,
    make_seed: Callable[[str], list[_Tile]],
    decompose: Callable[[list[_Tile]], list[_Tile]],
    polygons_for: Callable[[list[_Tile], float, complex], list[Polygon]],
    tile_kind: Callable[[_Tile], str],
) -> PenroseResult:
    """Run the common P2/P3 workflow, retaining family-specific decomposition."""
    request.validate()
    has_min_edge = request.min_edge > 0
    min_edge = request.min_edge if has_min_edge else 1.0
    if min_edge * _GRID == 0 or min_edge * min_edge == 0 or not math.isfinite(min_edge * min_edge):
        raise ValueError(f"{family} tile edge is outside the supported numeric range")

    tiles = make_seed(request.seed_kind)
    radius = request.target_radius / math.cos(math.pi / (4 * defaults.COVERAGE_QUAD_SEGMENTS))
    normalized_radius = radius / min_edge
    if not math.isfinite(normalized_radius):
        raise ValueError(f"{family} layout is outside the supported numeric range")

    def assess(patch: list[_Tile]) -> tuple[bool, float]:
        coverage = validated_coverage(polygons_for(patch, 1.0, 1 + 0j), 1.0, family)
        if not coverage.covers(_ORIGIN):
            raise ValueError(f"{family} decomposition has no covered area around the origin")
        inradius = coverage.boundary.distance(_ORIGIN)
        if inradius <= 0:
            raise ValueError(f"{family} decomposition has no covered area around the origin")
        return has_min_edge and inradius >= normalized_radius, inradius

    tiles, inradius, generations = grow_patch(tiles, request.ngen, assess, decompose)
    scale = normalized_radius / inradius * (1 + defaults.COVERAGE_SCALE_MARGIN)
    edge = min_edge * (max(1.0, scale) if has_min_edge else scale)
    if not math.isfinite(edge * edge):
        raise ValueError(f"{family} layout is outside the supported numeric range")
    rotation = cmath.exp(1j * math.radians(request.rotation_deg % 360))
    polygons = polygons_for(tiles, edge, rotation)
    coverage = validated_coverage(polygons, edge, family)
    target = _ORIGIN.buffer(radius, quad_segs=defaults.COVERAGE_QUAD_SEGMENTS)
    if target.difference(coverage).area > edge * edge * defaults.COVERAGE_AREA_TOLERANCE:
        raise ValueError(f"{family} decomposition could not cover the requested region")
    return [(tile_kind(tile), polygon) for tile, polygon in zip(tiles, polygons)], edge, generations
