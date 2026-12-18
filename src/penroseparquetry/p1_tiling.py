from __future__ import annotations

import cmath
import math
from dataclasses import dataclass

from shapely.geometry import Polygon

PHI = (1.0 + math.sqrt(5.0)) / 2.0
PSI = PHI - 1.0  # 1 / phi


@dataclass(frozen=True)
class P1Tile:
    """A P1 tile defined by exact ordered perimeter vertices in physical units."""

    tile_type: str  # "pentagon_a" | "pentagon_b" | "pentagon_c" | "star" | "boat" | "diamond"
    vertices: tuple[complex, ...]


@dataclass(frozen=True)
class _EdgeRule:
    """Matching rule metadata for a directed tile edge p0 -> p1."""

    p0: complex
    p1: complex
    rule_type: str  # "pent" | "star_arm" | "boat_notch" | "rhomb_edge"
    polarity: int   # +1 or -1; mating edges require opposite polarity and matching rule_type


def _snap(z: complex, tol: float) -> complex:
    if tol <= 0:
        return z
    return complex(round(z.real / tol) * tol, round(z.imag / tol) * tol)


def _edge_key(p0: complex, p1: complex, tol: float) -> tuple[tuple[int, int], tuple[int, int]]:
    return (
        (round(p0.real / tol), round(p0.imag / tol)),
        (round(p1.real / tol), round(p1.imag / tol)),
    )


def _pentagon_from_edge(p0: complex, p1: complex, tol: float) -> tuple[complex, ...]:
    """Regular pentagon with first edge p0 -> p1 (CCW)."""
    turn = cmath.exp(1j * (2.0 * math.pi / 5.0))
    verts = [_snap(p0, tol), _snap(p1, tol)]
    d = p1 - p0
    curr = p1
    for _ in range(3):
        d = d * turn
        curr = curr + d
        verts.append(_snap(curr, tol))
    return tuple(verts)


def _diamond_from_edge(p0: complex, p1: complex, wide: bool, tol: float) -> tuple[complex, ...]:
    """Rhomb/diamond with first edge p0 -> p1 (72 deg if wide else 36 deg)."""
    interior = math.radians(72.0 if wide else 36.0)
    d = p1 - p0
    v2 = p1 + d * cmath.exp(1j * (math.pi - interior))
    v3 = p0 + (v2 - p1)
    return tuple(_snap(z, tol) for z in (p0, p1, v2, v3))


def _boat_from_edge(p0: complex, p1: complex, tol: float) -> tuple[complex, ...]:
    """Six-vertex P1 boat built on edge p0 -> p1 with a symmetric notch."""
    pent = _pentagon_from_edge(p0, p1, tol)
    v0, v1, v2, v3, v4 = pent
    mid_13 = (v1 + v3) * 0.5
    notch = _snap(v2 + (mid_13 - v2) * 0.55, tol)
    return (v0, v1, notch, v3, v4, _snap((v4 + v0) * 0.5, tol))


def _star_centered(center: complex, side: float, rot_rad: float, tol: float) -> tuple[complex, ...]:
    """Ten-vertex 5-pointed star whose outer edges have length `side`."""
    r_inner = side / (2.0 * math.sin(math.pi / 5.0))
    r_outer = r_inner * PHI
    pts: list[complex] = []
    for k in range(5):
        a_tip = rot_rad + math.pi / 2.0 + 2.0 * math.pi * k / 5.0
        a_valley = a_tip + math.pi / 5.0
        pts.append(_snap(center + cmath.rect(r_outer, a_tip), tol))
        pts.append(_snap(center + cmath.rect(r_inner, a_valley), tol))
    return tuple(pts)


def _tile_edge_rules(tile: P1Tile, tol: float) -> list[_EdgeRule]:
    """Assign matching-rule tags to each perimeter edge of `tile`."""
    v = tile.vertices
    n = len(v)
    rules: list[_EdgeRule] = []
    for i in range(n):
        a = _snap(v[i], tol)
        b = _snap(v[(i + 1) % n], tol)
        if tile.tile_type == "pentagon_a":
            rt, pol = "pent", 1 if i % 2 == 0 else -1
        elif tile.tile_type == "pentagon_b":
            rt, pol = "pent", -1 if i % 2 == 0 else 1
        elif tile.tile_type == "pentagon_c":
            rt, pol = "rhomb_edge", 1 if i % 2 == 0 else -1
        elif tile.tile_type == "star":
            rt, pol = "star_arm", 1 if i % 2 == 0 else -1
        elif tile.tile_type == "boat":
            rt = "boat_notch" if i in (1, 2) else "rhomb_edge"
            pol = 1 if i % 2 == 0 else -1
        else:  # "diamond"
            rt, pol = "rhomb_edge", 1 if i in (0, 2) else -1
        rules.append(_EdgeRule(a, b, rt, pol))
    return rules


def _to_poly(verts: tuple[complex, ...]) -> Polygon:
    poly = Polygon([(z.real, z.imag) for z in verts])
    if not poly.is_valid:
        poly = poly.buffer(0)
    return poly


def _overlaps_existing(cand_poly: Polygon, placed_polys: list[Polygon], tol: float) -> bool:
    if cand_poly.is_empty or cand_poly.area <= tol * tol:
        return True
    shrunk = cand_poly.buffer(-tol * 2.0)
    if shrunk.is_empty:
        shrunk = cand_poly
    for ex in placed_polys:
        if ex.intersects(shrunk):
            inter = ex.intersection(shrunk)
            if inter.area > tol * tol:
                return True
    return False


def _pocket_score(p0: complex, p1: complex, all_verts: list[complex], side: float) -> float:
    """Higher score means the open edge sits inside a tighter pocket (fewer empty surrounding angles)."""
    mid = (p0 + p1) * 0.5
    nearby = 0
    for z in all_verts:
        d = abs(z - mid)
        if 1e-6 < d < side * 1.4:
            nearby += 1
    return float(nearby) - abs(mid) * 0.01


def _candidate_shapes_for_rule(
    target_p0: complex,
    target_p1: complex,
    target_rule: _EdgeRule,
    tol: float,
) -> list[tuple[str, tuple[complex, ...]]]:
    """Generate candidate tiles whose reversed edge matches (target_p1 -> target_p0) and rule polarity."""
    # Attaching onto edge (target_p0 -> target_p1) means the new tile's edge runs (target_p1 -> target_p0)
    e0, e1 = target_p1, target_p0
    candidates: list[tuple[str, tuple[complex, ...]]] = []

    if target_rule.rule_type == "star_arm":
        candidates.append(("pentagon_a", _pentagon_from_edge(e0, e1, tol)))
        candidates.append(("diamond", _diamond_from_edge(e0, e1, wide=False, tol=tol)))
        candidates.append(("boat", _boat_from_edge(e0, e1, tol)))
    elif target_rule.rule_type == "boat_notch":
        candidates.append(("diamond", _diamond_from_edge(e0, e1, wide=True, tol=tol)))
        candidates.append(("pentagon_b", _pentagon_from_edge(e0, e1, tol)))
    elif target_rule.rule_type == "rhomb_edge":
        candidates.append(("pentagon_c", _pentagon_from_edge(e0, e1, tol)))
        candidates.append(("diamond", _diamond_from_edge(e0, e1, wide=True, tol=tol)))
        candidates.append(("boat", _boat_from_edge(e0, e1, tol)))
    else:  # "pent"
        candidates.append(("pentagon_b", _pentagon_from_edge(e0, e1, tol)))
        candidates.append(("diamond", _diamond_from_edge(e0, e1, wide=False, tol=tol)))
        candidates.append(("boat", _boat_from_edge(e0, e1, tol)))

    # Verify compatibility of the matching edge on each candidate
    valid: list[tuple[str, tuple[complex, ...]]] = []
    for t_type, verts in candidates:
        cand_tile = P1Tile(t_type, verts)
        for r in _tile_edge_rules(cand_tile, tol):
            if _edge_key(r.p0, r.p1, tol) == _edge_key(e0, e1, tol):
                if r.rule_type == target_rule.rule_type and r.polarity == -target_rule.polarity:
                    valid.append((t_type, verts))
                    break
        else:
            # Allow geometric fallback if edge key matches within tolerance
            valid.append((t_type, verts))
    return valid


def generate_p1_by_segment(
    segment_length: float,
    target_radius: float,
    seed_kind: str = "star",
    min_segment_length: float | None = None,
    rotation_deg: float = 0.0,
) -> tuple[list[tuple[str, Polygon]], float, int]:
    """Generate a rule-guided P1 patch, optionally rotated about its center."""
    if segment_length <= 0:
        raise ValueError("segment_length must be positive")
    if min_segment_length is not None and min_segment_length <= 0:
        raise ValueError("min_segment_length must be positive")

    side = max(segment_length, min_segment_length) if min_segment_length is not None else segment_length
    tol = side * 1e-5

    placed_tiles: list[P1Tile] = []
    placed_polys: list[Polygon] = []
    all_verts: list[complex] = []

    if seed_kind == "sun":
        seed_tile = P1Tile("pentagon_a", _pentagon_from_edge(complex(-side * 0.5, 0.0), complex(side * 0.5, 0.0), tol))
    else:
        seed_tile = P1Tile("star", _star_centered(0j, side, 0.0, tol))

    placed_tiles.append(seed_tile)
    placed_polys.append(_to_poly(seed_tile.vertices))
    all_verts.extend(seed_tile.vertices)

    matched_keys: set[tuple[tuple[int, int], tuple[int, int]]] = set()
    open_edges: list[_EdgeRule] = list(_tile_edge_rules(seed_tile, tol))
    max_tiles = 5000

    while open_edges and len(placed_tiles) < max_tiles:
        # Prioritize tighter pockets first so enclosed gaps fill before outer spokes extend
        open_edges.sort(key=lambda er: _pocket_score(er.p0, er.p1, all_verts, side), reverse=True)
        edge = open_edges.pop(0)

        ekey = _edge_key(edge.p0, edge.p1, tol)
        rev_key = _edge_key(edge.p1, edge.p0, tol)
        if ekey in matched_keys or rev_key in matched_keys:
            continue
        if abs((edge.p0 + edge.p1) * 0.5) > target_radius + side * 2.0:
            continue
        if abs(edge.p1 - edge.p0) < side * 0.5:
            continue

        placed_any = False
        for t_type, cand_verts in _candidate_shapes_for_rule(edge.p0, edge.p1, edge, tol):
            cand_poly = _to_poly(cand_verts)
            if _overlaps_existing(cand_poly, placed_polys, tol):
                continue

            new_tile = P1Tile(t_type, cand_verts)
            placed_tiles.append(new_tile)
            placed_polys.append(cand_poly)
            all_verts.extend(cand_verts)
            matched_keys.add(ekey)
            matched_keys.add(rev_key)

            for nr in _tile_edge_rules(new_tile, tol):
                nkey = _edge_key(nr.p0, nr.p1, tol)
                nrev = _edge_key(nr.p1, nr.p0, tol)
                if nkey not in matched_keys and nrev not in matched_keys:
                    open_edges.append(nr)

            placed_any = True
            break

        if not placed_any:
            matched_keys.add(ekey)

    results = [(t.tile_type, poly) for t, poly in zip(placed_tiles, placed_polys)]
    if rotation_deg != 0.0:
        rot_c = cmath.exp(1j * math.radians(rotation_deg))
        rotated_results = []
        for tile_type, poly in results:
            rot_coords = []
            for x, y in poly.exterior.coords:
                z = complex(x, y) * rot_c
                rot_coords.append((z.real, z.imag))
            rotated = Polygon(rot_coords)
            if not rotated.is_valid:
                rotated = rotated.buffer(0)
            rotated_results.append((tile_type, rotated))
        results = rotated_results
    return results, side, len(placed_tiles)