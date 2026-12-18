import cmath
import math
from dataclasses import dataclass, field as dc_field
from typing import Literal

from shapely.affinity import scale, translate
from shapely.geometry import Point, Polygon, box

from .p1_tiling import generate_p1_by_segment
from .penrose import BtileL, BtileS, PenroseP3, phi

WEBSafe_LEVELS = (0x00, 0x33, 0x66, 0x99, 0xCC, 0xFF)


def snap_websafe(hex_color: str) -> str:
    """Snap any 6-digit hex color to the nearest of the 216 web-safe colors."""
    cleaned = hex_color.strip().lstrip("#")
    if len(cleaned) != 6:
        raise ValueError(f"Expected 6-digit hex color, got {hex_color!r}")
    parts = []
    for i in (0, 2, 4):
        val = int(cleaned[i : i + 2], 16)
        nearest = min(WEBSafe_LEVELS, key=lambda c: abs(c - val))
        parts.append(f"{nearest:02X}")
    return "#" + "".join(parts)


def default_min_edge(units: Literal["mm", "in"]) -> float:
    return 25.0 if units == "mm" else 1.0


@dataclass
class BorderBand:
    thickness: float
    color: str


@dataclass
class LayoutSpec:
    shape_kind: Literal["circle", "oval", "rectangle"]
    width: float
    height: float
    borders: list[BorderBand] = dc_field(default_factory=list)
    units: Literal["mm", "in"] = "mm"
    bleed_margin: float = 10.0
    ngen: int = 5
    tile_edge: float | None = None          # If None, computed from shape size
    min_tile_edge: float | None = None      # Floor for practical handling (default: 25 mm / 1 in)
    scale_with_shape: bool = True           # Scale edge length up for larger shapes
    shape_edge_divisor: float = 20.0        # Larger divisor -> smaller tiles; smaller -> larger tiles
    seed_kind: Literal["star", "sun"] = "star"
    rotation_deg: float = 0.0
    tiling_family: Literal["P3", "P2", "P1"] = "P3"
    tile_colors: dict[str, str] = dc_field(
        default_factory=lambda: {
            # P3 rhombs
            "p3_thick": "#003366",
            "p3_thin": "#FFFF00",
            # P2 kites & darts
            "p2_kite": "#003366",
            "p2_dart": "#FFCC00",
            # P1 pentagons, stars, boats, diamonds
            "pentagon_a": "#003366",
            "pentagon_b": "#336699",
            "pentagon_c": "#6699CC",
            "star": "#CC3333",
            "boat": "#FFCC00",
            "diamond": "#FF9900",
        }
    )


@dataclass
class TilePiece:
    tile_type: str
    color: str
    poly: Polygon
    full_interior: bool


@dataclass
class LayoutResult:
    outer: Polygon
    bands: list[tuple[Polygon, str]]
    field: Polygon
    bleed_zone: Polygon
    effective_tile_edge: float
    effective_ngen: int
    tiles: list[TilePiece]
    interior_count: int
    overlap_count: int


def make_outer_shape(spec: LayoutSpec) -> Polygon:
    if spec.width <= 0 or spec.height <= 0:
        raise ValueError("Shape width and height must be positive")
    if spec.shape_kind == "circle":
        return Point(0.0, 0.0).buffer(spec.width / 2.0, quad_segs=128)
    if spec.shape_kind == "oval":
        unit_circle = Point(0.0, 0.5).buffer(0.5, quad_segs=128)
        ellipse = scale(unit_circle, xfact=spec.width, yfact=spec.height, origin=(0.0, 0.5))
        return translate(ellipse, xoff=-spec.width / 2.0, yoff=-spec.height / 2.0)
    if spec.shape_kind == "rectangle":
        hw, hh = spec.width / 2.0, spec.height / 2.0
        return box(-hw, -hh, hw, hh)
    raise ValueError(f"Unsupported shape_kind: {spec.shape_kind}")


def build_borders_and_field(spec: LayoutSpec):
    if not (0 <= len(spec.borders) <= 3):
        raise ValueError("Supports between 0 and 3 border bands")

    outer = make_outer_shape(spec)
    current = outer
    bands: list[tuple[Polygon, str]] = []

    for band in spec.borders:
        if band.thickness < 0:
            raise ValueError("Border thickness cannot be negative")
        if band.thickness == 0:
            continue
        inner = current.buffer(-band.thickness, join_style="mitre", quad_segs=128)
        if inner.is_empty or inner.area <= 0:
            raise ValueError("Border thickness consumed the entire shape")
        ring = current.difference(inner)
        bands.append((ring, snap_websafe(band.color)))
        current = inner

    bleed = max(0.0, spec.bleed_margin)
    bleed_zone = current.buffer(bleed, join_style="mitre", quad_segs=128) if bleed > 0 else current
    return outer, bands, current, bleed_zone


def resolve_tile_edge(spec: LayoutSpec, field: Polygon) -> float:
    """Compute final rhomb edge length respecting shape scaling and minimum edge floor."""
    floor_edge = spec.min_tile_edge if spec.min_tile_edge is not None else default_min_edge(spec.units)
    if floor_edge <= 0:
        raise ValueError("min_tile_edge must be positive")

    f_minx, f_miny, f_maxx, f_maxy = field.bounds
    major_span = max(f_maxx - f_minx, f_maxy - f_miny)

    if spec.tile_edge is not None:
        if spec.tile_edge <= 0:
            raise ValueError("tile_edge must be positive")
        candidate = spec.tile_edge
    elif spec.scale_with_shape:
        div = spec.shape_edge_divisor if spec.shape_edge_divisor > 0 else 20.0
        candidate = major_span / div
    else:
        candidate = floor_edge

    return max(candidate, floor_edge)


def star_seeds() -> list[BtileL]:
    """Five B_L triangles in upper half-plane centered at (0, 0); reflect-x builds full star."""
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
    """Five B_S triangles in upper half-plane centered at (0, 0); reflect-x builds 10-petal sun[cite: 11]."""
    z = [cmath.exp(1j * k * math.pi / 5) for k in range(6)]
    return [
        BtileS(z[k], 0j, z[k + 1]) if k % 2 == 0 else BtileS(z[k + 1], 0j, z[k])
        for k in range(5)
    ]


def _needed_ngen_for_radius(target_radius: float, tile_edge: float, min_ngen: int) -> int:
    """Ensure enough deflations so a centered patch at tile_edge reaches target_radius."""
    n = max(0, min_ngen)
    while n < 9 and (0.8 * tile_edge * (phi ** n)) < target_radius:
        n += 1
    return n


def rhomb_perimeter_points(tile, rot_c: complex, total_scale: float) -> list[tuple[float, float]]:
    """Order rhomb corners cyclically around the perimeter [A, B, C, mirror_apex]."""
    corners = [tile.A, tile.B, tile.C, tile.mirror_apex()]
    return [((z * rot_c * total_scale).real, (z * rot_c * total_scale).imag) for z in corners]


def generate_p3_tiles(spec: LayoutSpec, field: Polygon, bleed_zone: Polygon):
    if spec.ngen < 0:
        raise ValueError("ngen cannot be negative")

    effective_edge = resolve_tile_edge(spec, field)

    b_minx, b_miny, b_maxx, b_maxy = bleed_zone.bounds
    max_r = max(
        math.hypot(b_minx, b_miny),
        math.hypot(b_minx, b_maxy),
        math.hypot(b_maxx, b_miny),
        math.hypot(b_maxx, b_maxy),
    )
    effective_ngen = _needed_ngen_for_radius(max_r, effective_edge, spec.ngen)

    seeds = star_seeds() if spec.seed_kind == "star" else sun_seeds()
    tiling = PenroseP3(
        ngen=effective_ngen,
        config={"draw-rhombuses": True, "reflect-x": True, "rotate": 0.0},
    )
    tiling.set_initial_tiles(seeds)
    tiling.make_tiling()
    if tiling.mismatches():
        raise RuntimeError(f"Matching-rule mismatches found: {len(tiling.mismatches())}")

    unit_side = tiling.side()
    total_scale = effective_edge / unit_side

    rot_rad = math.radians(spec.rotation_deg)
    rot_c = complex(math.cos(rot_rad), math.sin(rot_rad))

    thick_color = snap_websafe(spec.tile_colors.get("p3_thick", "#003366"))
    thin_color = snap_websafe(spec.tile_colors.get("p3_thin", "#FFFF00"))

    pieces: list[TilePiece] = []
    interior_count = 0
    overlap_count = 0

    for e in tiling.elements:
        is_thick = isinstance(e, BtileL)
        poly = Polygon(rhomb_perimeter_points(e, rot_c, total_scale))
        if not poly.is_valid:
            poly = poly.buffer(0)
        if poly.is_empty or not poly.intersects(bleed_zone):
            continue

        is_full_interior = poly.within(field)
        if is_full_interior:
            interior_count += 1
        else:
            overlap_count += 1

        pieces.append(
            TilePiece(
                tile_type="p3_thick" if is_thick else "p3_thin",
                color=thick_color if is_thick else thin_color,
                poly=poly,
                full_interior=is_full_interior,
            )
        )

    return pieces, interior_count, overlap_count, effective_edge, effective_ngen


def build_layout(spec: LayoutSpec) -> LayoutResult:
    outer, bands, field, bleed_zone = build_borders_and_field(spec)
    if spec.tiling_family == "P3":
        tiles, interior_count, overlap_count, eff_edge, eff_ngen = generate_p3_tiles(
            spec, field, bleed_zone
        )
    elif spec.tiling_family == "P1":
        tiles, interior_count, overlap_count, eff_edge, eff_ngen = generate_p1_tiles(
            spec, field, bleed_zone
        )
    else:
        raise ValueError(f"Unsupported tiling_family: {spec.tiling_family}")

    return LayoutResult(
        outer=outer,
        bands=bands,
        field=field,
        bleed_zone=bleed_zone,
        effective_tile_edge=eff_edge,
        effective_ngen=eff_ngen,
        tiles=tiles,
        interior_count=interior_count,
        overlap_count=overlap_count,
    )


def poly_to_svg_d(poly: Polygon) -> str:
    def ring_d(coords):
        parts = [f"M {coords[0][0]:.5f} {coords[0][1]:.5f}"]
        for x, y in coords[1:-1]:
            parts.append(f"L {x:.5f} {y:.5f}")
        parts.append("Z")
        return " ".join(parts)

    d = ring_d(list(poly.exterior.coords))
    for interior in poly.interiors:
        d += " " + ring_d(list(interior.coords))
    return d


def write_border_and_cnc_svg(filename: str, spec: LayoutSpec, result: LayoutResult) -> None:
    u = spec.units
    pad = 10.0 if u == "mm" else 0.25
    stroke_cnc = 0.4 if u == "mm" else 0.015
    stroke_band = 0.2 if u == "mm" else 0.008

    lines = _svg_header(result.outer.bounds, pad, u)
    lines.extend([
        f'  <g id="cnc_outline" fill="none" stroke="#000000" stroke-width="{stroke_cnc}">',
        f'    <path d="{poly_to_svg_d(result.outer)}"/>',
        "  </g>",
        f'  <g id="borders" stroke="#000000" stroke-width="{stroke_band}">',
    ])
    for idx, (ring, col) in enumerate(result.bands, start=1):
        for g in getattr(ring, "geoms", [ring]):
            if g.geom_type == "Polygon" and g.area > 1e-7:
                lines.append(f'    <path id="border_{idx}" fill="{col}" d="{poly_to_svg_d(g)}"/>')
    lines.extend([
        "  </g>",
        f'  <g id="inner_trim_reference" fill="none" stroke="#666666" '
        f'stroke-width="{stroke_band}" stroke-dasharray="2,2">',
        f'    <path d="{poly_to_svg_d(result.field)}"/>',
        "  </g>",
        "</g>\n</svg>",
    ])
    with open(filename, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))


def write_tiles_bleed_svg(filename: str, spec: LayoutSpec, result: LayoutResult) -> None:
    u = spec.units
    pad = 10.0 if u == "mm" else 0.25
    stroke_tile = 0.2 if u == "mm" else 0.008

    lines = _svg_header(result.bleed_zone.bounds, pad, u)
    lines.append(f'  <g id="veneer_tiles" stroke="#222222" stroke-width="{stroke_tile}">')
    for t in result.tiles:
        opacity = "1.0" if t.full_interior else "0.65"
        lines.append(
            f'    <path fill="{t.color}" fill-opacity="{opacity}" d="{poly_to_svg_d(t.poly)}"/>'
        )
    lines.extend([
        "  </g>",
        f'  <g id="hand_trim_guide" fill="none" stroke="#CC0000" '
        f'stroke-width="{stroke_tile}" stroke-dasharray="3,2">',
        f'    <path d="{poly_to_svg_d(result.field)}"/>',
        "  </g>",
        "</g>\n</svg>",
    ])
    with open(filename, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))


def _svg_header(bounds, pad: float, units: str) -> list[str]:
    minx, miny, maxx, maxy = bounds
    w = (maxx - minx) + 2 * pad
    h = (maxy - miny) + 2 * pad
    vx, vy = minx - pad, -(maxy + pad)
    return [
        '<?xml version="1.0" encoding="utf-8"?>',
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{w:.4f}{units}" height="{h:.4f}{units}" '
        f'viewBox="{vx:.5f} {vy:.5f} {w:.5f} {h:.5f}">',
        '<g transform="scale(1,-1)" stroke-linejoin="round">',
    ]


def write_combined_preview_svg(filename: str, spec: LayoutSpec, result: LayoutResult) -> None:
    u = spec.units
    pad = 20.0 if u == "mm" else 0.75
    stroke_cnc = 0.4 if u == "mm" else 0.015
    stroke_band = 0.25 if u == "mm" else 0.010

    o_minx, o_miny, o_maxx, o_maxy = result.outer.bounds
    b_minx, b_miny, b_maxx, b_maxy = result.bleed_zone.bounds
    combined_bounds = (
        min(o_minx, b_minx),
        min(o_miny, b_miny),
        max(o_maxx, b_maxx),
        max(o_maxy, b_maxy),
    )

    lines = _svg_header(combined_bounds, pad, u)

    # 1. Penrose tiles first (including bleed extending under the border)
    lines.append(f'  <g id="veneer_tiles" stroke="#111111" stroke-width="{stroke_band * 0.8}">')
    for t in result.tiles:
        lines.append(
            f'    <path fill="{t.color}" fill-opacity="1.0" d="{poly_to_svg_d(t.poly)}"/>'
        )
    lines.append("  </g>")

    # 2. Border bands drawn on top of overlapping tiles
    lines.append(f'  <g id="borders_overlay" stroke="#000000" stroke-width="{stroke_band}">')
    for idx, (ring, col) in enumerate(result.bands, start=1):
        for g in getattr(ring, "geoms", [ring]):
            if g.geom_type == "Polygon" and g.area > 1e-7:
                lines.append(f'    <path id="border_{idx}" fill="{col}" d="{poly_to_svg_d(g)}"/>')
    lines.append("  </g>")

    # 3. Hand-trim guide and outer CNC outline on top
    lines.extend([
        f'  <g id="hand_trim_guide" fill="none" stroke="#FF0000" '
        f'stroke-width="{stroke_band}" stroke-dasharray="3,2">',
        f'    <path d="{poly_to_svg_d(result.field)}"/>',
        "  </g>",
        f'  <g id="cnc_outline" fill="none" stroke="#000000" stroke-width="{stroke_cnc}">',
        f'    <path d="{poly_to_svg_d(result.outer)}"/>',
        "  </g>",
        "</g>\n</svg>",
    ])

    with open(filename, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))

def generate_p1_tiles(spec: LayoutSpec, field: Polygon, bleed_zone: Polygon):
    b_minx, b_miny, b_maxx, b_maxy = bleed_zone.bounds
    max_r = max(
        math.hypot(b_minx, b_miny),
        math.hypot(b_minx, b_maxy),
        math.hypot(b_maxx, b_miny),
        math.hypot(b_maxx, b_maxy),
    )

    requested_edge = spec.tile_edge if spec.tile_edge is not None else resolve_tile_edge(spec, field)
    min_edge = spec.min_tile_edge if spec.min_tile_edge is not None else default_min_edge(spec.units)

    raw_tiles, effective_edge, effective_layers = generate_p1_by_segment(
        segment_length=requested_edge,
        target_radius=max_r,
        seed_kind=spec.seed_kind,
        min_segment_length=min_edge,
    )

    rot_rad = math.radians(spec.rotation_deg)
    rot_c = cmath.exp(1j * rot_rad)

    pieces: list[TilePiece] = []
    interior_count = 0
    overlap_count = 0

    for tile_type, poly in raw_tiles:
        if spec.rotation_deg != 0.0:
            rot_coords = []
            for x, y in poly.exterior.coords:
                z = complex(x, y) * rot_c
                rot_coords.append((z.real, z.imag))
            poly = Polygon(rot_coords)
            if not poly.is_valid:
                poly = poly.buffer(0)

        if poly.is_empty or not poly.intersects(bleed_zone):
            continue

        color = snap_websafe(spec.tile_colors.get(tile_type, "#003366"))
        is_full_interior = poly.within(field)
        if is_full_interior:
            interior_count += 1
        else:
            overlap_count += 1

        pieces.append(
            TilePiece(
                tile_type=tile_type,
                color=color,
                poly=poly,
                full_interior=is_full_interior,
            )
        )

    return pieces, interior_count, overlap_count, effective_edge, effective_layers