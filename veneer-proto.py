import math
from dataclasses import dataclass
from typing import Literal

from shapely.geometry import Polygon, Point, box
from shapely.affinity import scale, translate

from penroseparquetry.penrose import PenroseP3, BtileL, BtileS, phi


WEBSafe_LEVELS = (0x00, 0x33, 0x66, 0x99, 0xCC, 0xFF)


def snap_websafe(hex_color: str) -> str:
    hex_color = hex_color.lstrip("#")
    if len(hex_color) != 6:
        raise ValueError(f"Expected 6-digit hex color, got #{hex_color}")
    snapped = []
    for i in (0, 2, 4):
        val = int(hex_color[i : i + 2], 16)
        nearest = min(WEBSafe_LEVELS, key=lambda c: abs(c - val))
        snapped.append(f"{nearest:02X}")
    return "#" + "".join(snapped)


@dataclass
class BorderBand:
    thickness: float
    color: str


@dataclass
class LayoutSpec:
    shape_kind: Literal["circle", "oval", "rectangle"]
    width: float
    height: float
    borders: list[BorderBand]
    units: Literal["mm", "in"] = "mm"
    bleed_margin: float = 8.0
    ngen: int = 5
    tile_edge: float = 14.0
    rotation_deg: float = 0.0
    thick_color: str = "#003366"
    thin_color: str = "#CCCC33"


def make_outer_shape(spec: LayoutSpec) -> Polygon:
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
        raise ValueError("Supports 0 to 3 border bands")

    outer = make_outer_shape(spec)
    current = outer
    bands: list[tuple[Polygon, str]] = []

    for band in spec.borders:
        if band.thickness <= 0:
            continue
        inner = current.buffer(-band.thickness, join_style="mitre", quad_segs=128)
        if inner.is_empty or inner.area <= 0:
            raise ValueError("Border thickness consumed the entire shape")
        ring = current.difference(inner)
        bands.append((ring, snap_websafe(band.color)))
        current = inner

    bleed_zone = current.buffer(max(0.0, spec.bleed_margin), join_style="mitre", quad_segs=128)
    return outer, bands, current, bleed_zone


def sun_seeds():
    # 10 B_S triangles around the origin (like example2/example4 in xnx/penrose)
    tiles = []
    for k in range(10):
        z1 = complex(math.cos(k * math.pi / 5), math.sin(k * math.pi / 5))
        z2 = complex(math.cos((k + 1) * math.pi / 5), math.sin((k + 1) * math.pi / 5))
        if k % 2 == 0:
            tiles.append(BtileS(z1, 0j, z2))
        else:
            tiles.append(BtileS(z2, 0j, z1))
    return tiles


def rhomb_perimeter_points(tile, rot_c: complex, total_scale: float):
    # A and C are base ends; B and mirror_apex() are opposite vertices -> cyclic [A, B, C, D]
    corners = [tile.A, tile.B, tile.C, tile.mirror_apex()]
    return [((z * rot_c * total_scale).real, (z * rot_c * total_scale).imag) for z in corners]


def generate_bleed_tiles(spec: LayoutSpec, field: Polygon, bleed_zone: Polygon):
    tiling = PenroseP3(
        ngen=spec.ngen,
        config={"draw-rhombuses": True, "reflect-x": True, "rotate": 0.0},
    )
    tiling.set_initial_tiles(sun_seeds())
    tiling.make_tiling()
    assert not tiling.mismatches(), "Matching-rule mismatch detected in raw P3 tiling"

    unit_side = tiling.side()
    scale_factor = spec.tile_edge / unit_side

    minx, miny, maxx, maxy = bleed_zone.bounds
    diag = math.hypot(maxx - minx, maxy - miny)
    patch_pts = [z for e in tiling.elements for z in (e.A, e.B, e.C, e.mirror_apex())]
    cur_max_r = max((abs(z) * scale_factor for z in patch_pts), default=1.0)
    cover_mult = max(1.0, (diag * 0.6) / max(cur_max_r, 1e-6))
    total_scale = scale_factor * cover_mult

    rot_rad = math.radians(spec.rotation_deg)
    rot_c = complex(math.cos(rot_rad), math.sin(rot_rad))

    thick_hex = snap_websafe(spec.thick_color)
    thin_hex = snap_websafe(spec.thin_color)

    kept_tiles = []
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

        kept_tiles.append({
            "tile_type": "p3_thick" if is_thick else "p3_thin",
            "color": thick_hex if is_thick else thin_hex,
            "poly": poly,
            "full_interior": is_full_interior,
        })

    return kept_tiles, interior_count, overlap_count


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


def write_border_and_cnc_svg(filename: str, spec: LayoutSpec, outer: Polygon, bands, field: Polygon):
    u = spec.units
    minx, miny, maxx, maxy = outer.bounds
    pad = 10.0 if u == "mm" else 0.25
    stroke_cnc = 0.4 if u == "mm" else 0.015
    stroke_band = 0.2 if u == "mm" else 0.008

    w = (maxx - minx) + 2 * pad
    h = (maxy - miny) + 2 * pad
    vx, vy = minx - pad, -(maxy + pad)

    lines = [
        '<?xml version="1.0" encoding="utf-8"?>',
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{w:.4f}{u}" height="{h:.4f}{u}" '
        f'viewBox="{vx:.5f} {vy:.5f} {w:.5f} {h:.5f}">',
        '<g transform="scale(1,-1)" stroke-linejoin="round">',
        f'  <g id="cnc_outline" fill="none" stroke="#000000" stroke-width="{stroke_cnc}">',
        f'    <path d="{poly_to_svg_d(outer)}"/>',
        "  </g>",
        f'  <g id="borders" stroke="#000000" stroke-width="{stroke_band}">',
    ]
    for idx, (ring, col) in enumerate(bands, start=1):
        for g in getattr(ring, "geoms", [ring]):
            if g.geom_type == "Polygon" and g.area > 1e-7:
                lines.append(f'    <path id="border_{idx}" fill="{col}" d="{poly_to_svg_d(g)}"/>')
    lines.extend([
        "  </g>",
        f'  <g id="inner_trim_reference" fill="none" stroke="#666666" '
        f'stroke-width="{stroke_band}" stroke-dasharray="2,2">',
        f'    <path d="{poly_to_svg_d(field)}"/>',
        "  </g>",
        "</g>\n</svg>",
    ])
    with open(filename, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))


def write_tiles_bleed_svg(filename: str, spec: LayoutSpec, bleed_zone: Polygon, field: Polygon, tiles):
    u = spec.units
    minx, miny, maxx, maxy = bleed_zone.bounds
    pad = 10.0 if u == "mm" else 0.25
    stroke_tile = 0.2 if u == "mm" else 0.008

    w = (maxx - minx) + 2 * pad
    h = (maxy - miny) + 2 * pad
    vx, vy = minx - pad, -(maxy + pad)

    lines = [
        '<?xml version="1.0" encoding="utf-8"?>',
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{w:.4f}{u}" height="{h:.4f}{u}" '
        f'viewBox="{vx:.5f} {vy:.5f} {w:.5f} {h:.5f}">',
        '<g transform="scale(1,-1)" stroke-linejoin="round">',
        f'  <g id="veneer_tiles" stroke="#222222" stroke-width="{stroke_tile}">',
    ]
    for t in tiles:
        opacity = "1.0" if t["full_interior"] else "0.65"
        lines.append(
            f'    <path fill="{t["color"]}" fill-opacity="{opacity}" d="{poly_to_svg_d(t["poly"])}"/>'
        )
    lines.extend([
        "  </g>",
        f'  <g id="hand_trim_guide" fill="none" stroke="#CC0000" '
        f'stroke-width="{stroke_tile}" stroke-dasharray="3,2">',
        f'    <path d="{poly_to_svg_d(field)}"/>',
        "  </g>",
        "</g>\n</svg>",
    ])
    with open(filename, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))


def write_combined_preview_svg(
    filename: str,
    spec: LayoutSpec,
    outer: Polygon,
    bands,
    field: Polygon,
    bleed_zone: Polygon,
    tiles,
):
    u = spec.units
    minx, miny, maxx, maxy = bleed_zone.bounds
    pad = 10.0 if u == "mm" else 0.25
    stroke_cnc = 0.4 if u == "mm" else 0.015
    stroke_band = 0.25 if u == "mm" else 0.010

    w = (maxx - minx) + 2 * pad
    h = (maxy - miny) + 2 * pad
    vx, vy = minx - pad, -(maxy + pad)

    lines = [
        '<?xml version="1.0" encoding="utf-8"?>',
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{w:.4f}{u}" height="{h:.4f}{u}" '
        f'viewBox="{vx:.5f} {vy:.5f} {w:.5f} {h:.5f}">',
        '<g transform="scale(1,-1)" stroke-linejoin="round">',
        # 1. Penrose tiles first (including bleed extending under the border)
        f'  <g id="veneer_tiles" stroke="#111111" stroke-width="{stroke_band * 0.8}">',
    ]
    for t in tiles:
        opacity = "1.0" if t["full_interior"] else "0.75"
        lines.append(
            f'    <path fill="{t["color"]}" fill-opacity="{opacity}" d="{poly_to_svg_d(t["poly"])}"/>'
        )
    lines.append("  </g>")

    # 2. Border bands drawn ON TOP of the overlapping tiles
    lines.append(f'  <g id="borders_overlay" stroke="#000000" stroke-width="{stroke_band}">')
    for idx, (ring, col) in enumerate(bands, start=1):
        for g in getattr(ring, "geoms", [ring]):
            if g.geom_type == "Polygon" and g.area > 1e-7:
                lines.append(f'    <path id="border_{idx}" fill="{col}" d="{poly_to_svg_d(g)}"/>')
    lines.append("  </g>")

    # 3. Hand-trim guide & outer CNC outline on top for inspection
    lines.extend([
        f'  <g id="hand_trim_guide" fill="none" stroke="#FF0000" '
        f'stroke-width="{stroke_band}" stroke-dasharray="3,2">',
        f'    <path d="{poly_to_svg_d(field)}"/>',
        "  </g>",
        f'  <g id="cnc_outline" fill="none" stroke="#000000" stroke-width="{stroke_cnc}">',
        f'    <path d="{poly_to_svg_d(outer)}"/>',
        "  </g>",
        "</g>\n</svg>",
    ])
    with open(filename, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))


if __name__ == "__main__":
    # Start with a 355.6 mm (~14") circle and a single 6.35 mm (~1/4") border
    spec = LayoutSpec(
        shape_kind="circle",
        width=355.6,
        height=355.6,
        units="mm",
        bleed_margin=8.0,
        borders=[BorderBand(6.35, "#FF6600")],
        ngen=5,
        tile_edge=14.0,
    )

    outer, bands, field, bleed_zone = build_borders_and_field(spec)
    tiles, interior_cnt, overlap_cnt = generate_bleed_tiles(spec, field, bleed_zone)

    write_border_and_cnc_svg("out_borders_and_cnc.svg", spec, outer, bands, field)
    write_tiles_bleed_svg("out_tiles_bleed.svg", spec, bleed_zone, field, tiles)
    write_combined_preview_svg(
        "out_combined_preview.svg", spec, outer, bands, field, bleed_zone, tiles
    )

    print(f"Kept whole tiles: {len(tiles)} (full interior: {interior_cnt}, "
          f"overlap/trim zone: {overlap_cnt})")