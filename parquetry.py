import math
from dataclasses import dataclass, field as dc_field
from typing import Literal

from shapely.affinity import scale, translate
from shapely.geometry import Point, Polygon, box

from penrose import BtileL, BtileS, PenroseP3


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
    bleed_margin: float = 8.0
    ngen: int = 5
    tile_edge: float = 14.0
    rotation_deg: float = 0.0
    tiling_family: Literal["P3"] = "P3"
    tile_colors: dict[str, str] = dc_field(
        default_factory=lambda: {
            "p3_thick": "#003366",
            "p3_thin": "#FFFF00",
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


def sun_seeds() -> list[BtileS]:
    """Ten B_S Robinson triangles arranged around the origin to form a sun seed[cite: 2, 4]."""
    tiles = []
    for k in range(10):
        z1 = complex(math.cos(k * math.pi / 5), math.sin(k * math.pi / 5))
        z2 = complex(math.cos((k + 1) * math.pi / 5), math.sin((k + 1) * math.pi / 5))
        if k % 2 == 0:
            tiles.append(BtileS(z1, 0j, z2))
        else:
            tiles.append(BtileS(z2, 0j, z1))
    return tiles


def rhomb_perimeter_points(tile, rot_c: complex, total_scale: float) -> list[tuple[float, float]]:
    """Order rhomb corners cyclically around the perimeter [A, B, C, mirror_apex][cite: 4]."""
    corners = [tile.A, tile.B, tile.C, tile.mirror_apex()]
    return [((z * rot_c * total_scale).real, (z * rot_c * total_scale).imag) for z in corners]


def generate_p3_tiles(spec: LayoutSpec, field: Polygon, bleed_zone: Polygon):
    if spec.tile_edge <= 0:
        raise ValueError("tile_edge must be positive")
    if spec.ngen < 0:
        raise ValueError("ngen cannot be negative")

    tiling = PenroseP3(
        ngen=spec.ngen,
        config={"draw-rhombuses": True, "reflect-x": True, "rotate": 0.0},
    )
    tiling.set_initial_tiles(sun_seeds())
    tiling.make_tiling()
    if tiling.mismatches():
        raise RuntimeError(f"Matching-rule mismatches found: {len(tiling.mismatches())}")

    unit_side = tiling.side()
    total_scale = spec.tile_edge / unit_side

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

    return pieces, interior_count, overlap_count


def build_layout(spec: LayoutSpec) -> LayoutResult:
    if spec.tiling_family != "P3":
        raise ValueError(f"Unsupported tiling_family in V1.0 P3 module: {spec.tiling_family}")
    outer, bands, field, bleed_zone = build_borders_and_field(spec)
    tiles, interior_count, overlap_count = generate_p3_tiles(spec, field, bleed_zone)
    return LayoutResult(
        outer=outer,
        bands=bands,
        field=field,
        bleed_zone=bleed_zone,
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


def write_combined_preview_svg(filename: str, spec: LayoutSpec, result: LayoutResult) -> None:
    u = spec.units
    pad = 10.0 if u == "mm" else 0.25
    stroke_cnc = 0.4 if u == "mm" else 0.015
    stroke_band = 0.25 if u == "mm" else 0.010

    lines = _svg_header(result.bleed_zone.bounds, pad, u)
    lines.append(f'  <g id="veneer_tiles" stroke="#111111" stroke-width="{stroke_band * 0.8}">')
    for t in result.tiles:
        opacity = "1.0" if t.full_interior else "0.75"
        lines.append(
            f'    <path fill="{t.color}" fill-opacity="{opacity}" d="{poly_to_svg_d(t.poly)}"/>'
        )
    lines.append("  </g>")

    lines.append(f'  <g id="borders_overlay" stroke="#000000" stroke-width="{stroke_band}">')
    for idx, (ring, col) in enumerate(result.bands, start=1):
        for g in getattr(ring, "geoms", [ring]):
            if g.geom_type == "Polygon" and g.area > 1e-7:
                lines.append(f'    <path id="border_{idx}" fill="{col}" d="{poly_to_svg_d(g)}"/>')
    lines.append("  </g>")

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