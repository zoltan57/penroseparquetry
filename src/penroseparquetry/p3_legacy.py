"""Adapter for the existing upstream-derived P3 implementation, not a clean-room replacement."""

import cmath
import math
from collections.abc import Iterator

from shapely.geometry import Polygon

from .penrose import BtileL, BtileS, PenroseP3, RobinsonTriangle, phi


def star_seeds() -> list[BtileL]:
    """Five B_L triangles in the upper half-plane; reflection builds the full star."""
    def polar(r: float, deg: float) -> complex:
        return cmath.rect(r, math.radians(deg))

    tiles = []
    for k in range(5):
        if k % 2 == 0:
            b, c = polar(1.0, 36 * k), polar(phi, 36 * (k + 1))
        else:
            b, c = polar(1.0, 36 * (k + 1)), polar(phi, 36 * k)
        tiles.append(BtileL(0j, b, c))
    return tiles


def sun_seeds() -> list[BtileS]:
    """Five B_S triangles in the upper half-plane; reflection builds the full sun."""
    z = [cmath.exp(1j * k * math.pi / 5) for k in range(6)]
    return [
        BtileS(z[k], 0j, z[k + 1]) if k % 2 == 0 else BtileS(z[k + 1], 0j, z[k])
        for k in range(5)
    ]


def _needed_ngen_for_radius(target_radius: float, tile_edge: float, min_ngen: int) -> int:
    n = max(0, min_ngen)
    while n < 9 and (0.8 * tile_edge * (phi ** n)) < target_radius:
        n += 1
    return n


def rhomb_perimeter_points(
    tile: RobinsonTriangle, rot_c: complex, total_scale: float
) -> list[tuple[float, float]]:
    corners = [tile.A, tile.B, tile.C, tile.mirror_apex()]
    return [((z * rot_c * total_scale).real, (z * rot_c * total_scale).imag) for z in corners]


def _generate_p3_patch(
    target_radius: float,
    tile_edge: float,
    min_ngen: int,
    seed_kind: str,
    rotation_deg: float,
) -> tuple[Iterator[tuple[str, Polygon]], int]:
    """Generate P3 geometry through the existing legacy engine."""
    effective_ngen = _needed_ngen_for_radius(target_radius, tile_edge, min_ngen)
    seeds = star_seeds() if seed_kind == "star" else sun_seeds()
    tiling = PenroseP3(
        ngen=effective_ngen,
        config={"draw-rhombuses": True, "reflect-x": True, "rotate": 0.0},
    )
    tiling.set_initial_tiles(seeds)
    tiling.make_tiling()
    if tiling.mismatches():
        raise RuntimeError(f"Matching-rule mismatches found: {len(tiling.mismatches())}")

    total_scale = tile_edge / tiling.side()
    rot_rad = math.radians(rotation_deg)
    rot_c = complex(math.cos(rot_rad), math.sin(rot_rad))

    def tiles() -> Iterator[tuple[str, Polygon]]:
        for element in tiling.elements:
            poly = Polygon(rhomb_perimeter_points(element, rot_c, total_scale))
            if not poly.is_valid:
                poly = poly.buffer(0)
            tile_type = "p3_thick" if isinstance(element, BtileL) else "p3_thin"
            yield tile_type, poly

    return tiles(), effective_ngen
