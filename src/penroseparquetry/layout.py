import math
from collections.abc import Iterable
from dataclasses import dataclass, field as dc_field
from typing import Literal

from shapely.affinity import scale
from shapely.geometry import Point, Polygon, box

from .edge_profiles import ProfileKind, validate_parabolic_apex, validate_parabolic_intensity
from .p1_tiling import generate_p1
from .p2_tiling import generate_p2
from .p3_tiling import P3_COLOR_RULES, generate_p3

WEBSafe_LEVELS = (0x00, 0x33, 0x66, 0x99, 0xCC, 0xFF)
P3_EXTRA_COLORS = {
    "p3_orientation_1": "#339999",
    "p3_orientation_2": "#FFCC66",
    "p3_orientation_3": "#FF9966",
    "p3_orientation_4": "#CC3333",
    "p3_orientation_5": "#996699",
    "p3_vertex_3": "#99CCFF",
    "p3_vertex_4": "#3399CC",
    "p3_vertex_5": "#FFCC00",
    "p3_vertex_6": "#FF9900",
    "p3_vertex_7": "#CC3333",
}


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
    min_tile_edge: float | None = None      # Floor for practical handling (default: 25 mm / 1 in)
    seed_kind: Literal["star", "sun"] = "star"
    rotation_deg: float = 0.0
    tiling_family: Literal["P3", "P2", "P1"] = "P3"
    tile_colors: dict[str, str] = dc_field(
        default_factory=lambda: {
            # P3 rhombs
            "p3_thick": "#003366",
            "p3_thin": "#FFFF00",
            "p3_thick_sun_white": "#FFCC00",
            "p3_thick_sun_black": "#CC3333",
            **P3_EXTRA_COLORS,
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
    p3_parabolic: bool = False
    p3_sun_highlight: bool = False
    p1_profiled: bool = False
    p1_profile_kind: ProfileKind = "spike"
    edge_profile: ProfileKind | None = None
    parabolic_intensity: float = 100.0
    parabolic_apex: float = 30.0
    p3_orientation_highlight: bool = False
    p3_vertex_highlight: bool = False
    p3_color_priority: tuple[str, ...] = P3_COLOR_RULES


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
        unit_circle = Point(0.0, 0.0).buffer(1.0, quad_segs=128)
        return scale(unit_circle, xfact=spec.width / 2, yfact=spec.height / 2, origin=(0.0, 0.0))
    if spec.shape_kind == "rectangle":
        hw, hh = spec.width / 2.0, spec.height / 2.0
        return box(-hw, -hh, hw, hh)
    raise ValueError(f"Unsupported shape_kind: {spec.shape_kind}")


def validate_bleed_margin(bleed: float) -> None:
    if not math.isfinite(bleed) or bleed < 0:
        raise ValueError("Bleed must be finite and non-negative")


def build_borders_and_field(spec: LayoutSpec):
    if not (0 <= len(spec.borders) <= 3):
        raise ValueError("Supports between 0 and 3 border bands")
    validate_bleed_margin(spec.bleed_margin)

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

    bleed = spec.bleed_margin
    bleed_zone = current.buffer(bleed, join_style="mitre", quad_segs=128) if bleed > 0 else current
    return outer, bands, current, bleed_zone


def resolve_min_tile_edge(spec: LayoutSpec) -> float:
    """Resolve the minimum tile edge in the selected units."""
    floor_edge = spec.min_tile_edge if spec.min_tile_edge is not None else default_min_edge(spec.units)
    if not math.isfinite(floor_edge) or floor_edge <= 0:
        raise ValueError("min_tile_edge must be finite and positive")
    return floor_edge


def _build_tile_pieces(
    raw_tiles: Iterable[tuple[str, Polygon]],
    colors: dict[str, str],
    field: Polygon,
    bleed_zone: Polygon,
) -> tuple[list[TilePiece], int, int]:
    pieces: list[TilePiece] = []
    interior_count = 0
    overlap_count = 0
    for tile_type, poly in raw_tiles:
        if poly.is_empty or not poly.intersects(bleed_zone):
            continue
        color = snap_websafe(colors.get(tile_type, "#003366"))
        is_full_interior = poly.within(field)
        if is_full_interior:
            interior_count += 1
        else:
            overlap_count += 1
        pieces.append(TilePiece(tile_type, color, poly, is_full_interior))
    return pieces, interior_count, overlap_count


def generate_p3_tiles(spec: LayoutSpec, field: Polygon, bleed_zone: Polygon):
    for rule, enabled in (
        ("orientation", spec.p3_orientation_highlight),
        ("vertex", spec.p3_vertex_highlight),
    ):
        if enabled:
            missing = [
                key for key in P3_EXTRA_COLORS
                if key.startswith(f"p3_{rule}_") and key not in spec.tile_colors
            ]
            if missing:
                raise ValueError(f"Missing P3 {rule} colors: {', '.join(missing)}")
    max_r = max(math.hypot(x, y) for x, y in bleed_zone.exterior.coords)
    raw_tiles, effective_edge, effective_ngen = generate_p3(
        min_edge=resolve_min_tile_edge(spec),
        target_radius=max_r,
        ngen=spec.ngen,
        seed_kind=spec.seed_kind,
        rotation_deg=spec.rotation_deg,
        parabolic=spec.p3_parabolic,
        profile_kind=spec.edge_profile,
        parabolic_intensity=spec.parabolic_intensity,
        parabolic_apex=spec.parabolic_apex,
        sun_coloring=spec.p3_sun_highlight,
        orientation_coloring=spec.p3_orientation_highlight,
        vertex_coloring=spec.p3_vertex_highlight,
        color_priority=spec.p3_color_priority,
    )
    pieces, interior_count, overlap_count = _build_tile_pieces(
        raw_tiles,
        {
            "p3_thick": spec.tile_colors.get("p3_thick", "#003366"),
            "p3_thin": spec.tile_colors.get("p3_thin", "#FFFF00"),
            "p3_thick_sun_white": spec.tile_colors.get(
                "p3_thick_sun_white", spec.tile_colors.get("p3_thick", "#003366")
            ),
            "p3_thick_sun_black": spec.tile_colors.get(
                "p3_thick_sun_black", spec.tile_colors.get("p3_thick", "#003366")
            ),
            **{
                f"{kind}_{key.removeprefix('p3_')}": color
                for key, color in spec.tile_colors.items()
                if key.startswith(("p3_orientation_", "p3_vertex_"))
                for kind in ("p3_thick", "p3_thin")
            },
        },
        field,
        bleed_zone,
    )
    return pieces, interior_count, overlap_count, effective_edge, effective_ngen


def build_layout(spec: LayoutSpec) -> LayoutResult:
    validate_parabolic_intensity(spec.parabolic_intensity)
    validate_parabolic_apex(spec.parabolic_apex)
    if spec.edge_profile is not None and (spec.p1_profiled or spec.p3_parabolic):
        raise ValueError("Choose only one edge profile option")
    if spec.p3_parabolic and spec.tiling_family != "P3":
        raise ValueError("Parabolic edges are available only for P3")
    if spec.p1_profiled and spec.tiling_family != "P1":
        raise ValueError("Profiled edges are available only for P1")
    outer, bands, field, bleed_zone = build_borders_and_field(spec)
    if spec.tiling_family == "P3":
        tiles, interior_count, overlap_count, eff_edge, eff_ngen = generate_p3_tiles(
            spec, field, bleed_zone
        )
    elif spec.tiling_family == "P1":
        tiles, interior_count, overlap_count, eff_edge, eff_ngen = generate_p1_tiles(
            spec, field, bleed_zone
        )
    elif spec.tiling_family == "P2":
        max_r = max(math.hypot(x, y) for x, y in bleed_zone.exterior.coords)
        raw_tiles, eff_edge, eff_ngen = generate_p2(
            min_edge=resolve_min_tile_edge(spec),
            target_radius=max_r,
            ngen=spec.ngen,
            seed_kind=spec.seed_kind,
            rotation_deg=spec.rotation_deg,
            profile_kind=spec.edge_profile,
            parabolic_intensity=spec.parabolic_intensity,
            parabolic_apex=spec.parabolic_apex,
        )
        tiles, interior_count, overlap_count = _build_tile_pieces(
            raw_tiles, spec.tile_colors, field, bleed_zone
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


def render_borders_svg(spec: LayoutSpec, result: LayoutResult) -> str:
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
    return "\n".join(lines)


def write_borders_svg(filename: str, spec: LayoutSpec, result: LayoutResult) -> None:
    svg = render_borders_svg(spec, result)
    with open(filename, "w", encoding="utf-8") as f:
        f.write(svg)


def render_tiles_bleed_svg(spec: LayoutSpec, result: LayoutResult) -> str:
    u = spec.units
    pad = 10.0 if u == "mm" else 0.25
    stroke_tile = 0.2 if u == "mm" else 0.008

    bounds = result.bleed_zone.bounds
    if spec.p3_parabolic or spec.p1_profiled or spec.edge_profile is not None:
        # Include whole profiled tiles without changing the straight-tile viewport.
        for tile in result.tiles:
            minx, miny, maxx, maxy = tile.poly.bounds
            bounds = (
                min(bounds[0], minx), min(bounds[1], miny),
                max(bounds[2], maxx), max(bounds[3], maxy),
            )
    lines = _svg_header(bounds, pad, u)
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
    return "\n".join(lines)


def write_tiles_bleed_svg(filename: str, spec: LayoutSpec, result: LayoutResult) -> None:
    svg = render_tiles_bleed_svg(spec, result)
    with open(filename, "w", encoding="utf-8") as f:
        f.write(svg)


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


def render_combined_preview_svg(spec: LayoutSpec, result: LayoutResult) -> str:
    u = spec.units
    pad = 20.0 if u == "mm" else 0.75
    stroke_cnc = 0.4 if u == "mm" else 0.015
    stroke_band = 0.25 if u == "mm" else 0.010

    lines = _svg_header(result.outer.bounds, pad, u)
    lines.extend([
        '  <defs><clipPath id="field_clip" clipPathUnits="userSpaceOnUse">',
        f'    <path d="{poly_to_svg_d(result.field)}"/>',
        '  </clipPath></defs>',
        f'  <g id="veneer_tiles" clip-path="url(#field_clip)" '
        f'stroke="#111111" stroke-width="{stroke_band * 0.8}">',
    ])
    for t in result.tiles:
        lines.append(
            f'    <path fill="{t.color}" fill-opacity="1.0" d="{poly_to_svg_d(t.poly)}"/>'
        )
    lines.append("  </g>")

    lines.append(f'  <g id="borders_overlay" stroke="#000000" stroke-width="{stroke_band}">')
    for idx, (ring, col) in enumerate(result.bands, start=1):
        for g in getattr(ring, "geoms", [ring]):
            if g.geom_type == "Polygon" and g.area > 1e-7:
                lines.append(f'    <path id="border_{idx}" fill="{col}" d="{poly_to_svg_d(g)}"/>')
    lines.append("  </g>")

    lines.extend([
        f'  <g id="cnc_outline" fill="none" stroke="#000000" stroke-width="{stroke_cnc}">',
        f'    <path d="{poly_to_svg_d(result.outer)}"/>',
        "  </g>",
        "</g>\n</svg>",
    ])
    return "\n".join(lines)


def write_combined_preview_svg(filename: str, spec: LayoutSpec, result: LayoutResult) -> None:
    svg = render_combined_preview_svg(spec, result)
    with open(filename, "w", encoding="utf-8") as f:
        f.write(svg)


def generate_p1_tiles(spec: LayoutSpec, field: Polygon, bleed_zone: Polygon):
    max_r = max(math.hypot(x, y) for x, y in bleed_zone.exterior.coords)

    min_edge = resolve_min_tile_edge(spec)
    raw_tiles, effective_edge, effective_generations = generate_p1(
        min_edge=min_edge,
        target_radius=max_r,
        ngen=spec.ngen,
        seed_kind=spec.seed_kind,
        rotation_deg=spec.rotation_deg,
        profiled=spec.p1_profiled or spec.edge_profile is not None,
        profile_kind=spec.edge_profile or spec.p1_profile_kind,
        parabolic_intensity=spec.parabolic_intensity,
        parabolic_apex=spec.parabolic_apex,
    )

    pieces, interior_count, overlap_count = _build_tile_pieces(
        raw_tiles, spec.tile_colors, field, bleed_zone
    )
    return pieces, interior_count, overlap_count, effective_edge, effective_generations