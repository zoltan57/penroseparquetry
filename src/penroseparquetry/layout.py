import math
from collections.abc import Iterable
from dataclasses import dataclass, field as dc_field
from typing import Literal

from shapely.affinity import scale
from shapely.geometry import Point, Polygon, box

from . import config as defaults
from .config import DEFAULT_TILE_COLORS, P3_ORIENTATION_AND_VERTEX_COLOR_KEYS
from .edge_profiles import ProfileKind, validate_parabolic_apex, validate_parabolic_intensity
from .p1_tiling import generate_p1
from .p2_tiling import generate_p2
from .p3_tiling import P3_COLOR_RULES, generate_p3

WEBSafe_LEVELS = defaults.WEB_SAFE_LEVELS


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
    min_tile_edge: float = defaults.NO_MINIMUM_TILE_EDGE
    borders: list[BorderBand] = dc_field(default_factory=list)
    units: Literal["mm", "in"] = defaults.DEFAULT_UNITS
    bleed_margin: float = defaults.API_BLEED_MARGIN
    ngen: int = defaults.DEFAULT_GENERATIONS
    seed_kind: Literal["star", "sun"] = defaults.DEFAULT_SEED
    rotation_deg: float = defaults.DEFAULT_ROTATION_DEGREES
    tiling_family: Literal["P3", "P2", "P1"] = defaults.DEFAULT_TILING_FAMILY
    tile_colors: dict[str, str] = dc_field(default_factory=lambda: dict(DEFAULT_TILE_COLORS))
    p3_parabolic: bool = False
    p3_sun_highlight: bool = defaults.API_P3_SUN_HIGHLIGHT
    p1_profiled: bool = False
    p1_profile_kind: ProfileKind = defaults.API_P1_PROFILE_KIND
    edge_profile: ProfileKind | None = None
    parabolic_intensity: float = defaults.DEFAULT_PARABOLIC_INTENSITY
    parabolic_apex: float = defaults.API_PARABOLIC_APEX
    p3_orientation_highlight: bool = defaults.DEFAULT_P3_ORIENTATION_HIGHLIGHT
    p3_vertex_highlight: bool = defaults.DEFAULT_P3_VERTEX_HIGHLIGHT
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
        return Point(0.0, 0.0).buffer(spec.width / 2.0, quad_segs=defaults.SHAPE_QUAD_SEGMENTS)
    if spec.shape_kind == "oval":
        unit_circle = Point(0.0, 0.0).buffer(1.0, quad_segs=defaults.SHAPE_QUAD_SEGMENTS)
        return scale(unit_circle, xfact=spec.width / 2, yfact=spec.height / 2, origin=(0.0, 0.0))
    if spec.shape_kind == "rectangle":
        hw, hh = spec.width / 2.0, spec.height / 2.0
        return box(-hw, -hh, hw, hh)
    raise ValueError(f"Unsupported shape_kind: {spec.shape_kind}")


def validate_bleed_margin(bleed: float) -> None:
    if not math.isfinite(bleed) or bleed < 0:
        raise ValueError("Bleed must be finite and non-negative")


def build_borders_and_field(spec: LayoutSpec):
    if not (0 <= len(spec.borders) <= defaults.MAX_BORDERS):
        raise ValueError(f"Supports between 0 and {defaults.MAX_BORDERS} border bands")
    validate_bleed_margin(spec.bleed_margin)

    outer = make_outer_shape(spec)
    current = outer
    bands: list[tuple[Polygon, str]] = []

    for band in spec.borders:
        if band.thickness < 0:
            raise ValueError("Border thickness cannot be negative")
        if band.thickness == 0:
            continue
        inner = current.buffer(-band.thickness, join_style="mitre", quad_segs=defaults.SHAPE_QUAD_SEGMENTS)
        if inner.is_empty or inner.area <= 0:
            raise ValueError("Border thickness consumed the entire shape")
        ring = current.difference(inner)
        bands.append((ring, snap_websafe(band.color)))
        current = inner

    bleed = spec.bleed_margin
    bleed_zone = current.buffer(bleed, join_style="mitre", quad_segs=defaults.SHAPE_QUAD_SEGMENTS) if bleed > 0 else current
    return outer, bands, current, bleed_zone


def resolve_min_tile_edge(spec: LayoutSpec) -> float:
    """Validate the minimum tile edge in the selected units."""
    floor_edge = spec.min_tile_edge
    if not math.isfinite(floor_edge) or floor_edge < 0:
        raise ValueError("min_tile_edge must be finite and non-negative")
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
        color = snap_websafe(colors.get(tile_type, defaults.UNKNOWN_TILE_COLOR))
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
                key for key in P3_ORIENTATION_AND_VERTEX_COLOR_KEYS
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
            "p3_thick": spec.tile_colors.get("p3_thick", DEFAULT_TILE_COLORS["p3_thick"]),
            "p3_thin": spec.tile_colors.get("p3_thin", DEFAULT_TILE_COLORS["p3_thin"]),
            "p3_thick_sun_white": spec.tile_colors.get(
                "p3_thick_sun_white", spec.tile_colors.get("p3_thick", DEFAULT_TILE_COLORS["p3_thick"])
            ),
            "p3_thick_sun_black": spec.tile_colors.get(
                "p3_thick_sun_black", spec.tile_colors.get("p3_thick", DEFAULT_TILE_COLORS["p3_thick"])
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
    pad = defaults.SVG_PADDING[u]
    stroke_cnc = defaults.CNC_STROKE_WIDTH[u]
    stroke_band = defaults.TILE_STROKE_WIDTH[u]

    lines = _svg_header(result.outer.bounds, pad, u)
    lines.extend([
        f'  <g id="cnc_outline" fill="none" stroke="{defaults.OUTLINE_COLOR}" stroke-width="{stroke_cnc}">',
        f'    <path d="{poly_to_svg_d(result.outer)}"/>',
        "  </g>",
        f'  <g id="borders" stroke="{defaults.OUTLINE_COLOR}" stroke-width="{stroke_band}">',
    ])
    for idx, (ring, col) in enumerate(result.bands, start=1):
        for g in getattr(ring, "geoms", [ring]):
            if g.geom_type == "Polygon" and g.area > defaults.MIN_BORDER_FRAGMENT_AREA:
                lines.append(f'    <path id="border_{idx}" fill="{col}" d="{poly_to_svg_d(g)}"/>')
    lines.extend([
        "  </g>",
        f'  <g id="inner_trim_reference" fill="none" stroke="{defaults.INNER_TRIM_COLOR}" '
        f'stroke-width="{stroke_band}" stroke-dasharray="{defaults.INNER_TRIM_DASH}">',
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
    pad = defaults.SVG_PADDING[u]
    stroke_tile = defaults.TILE_STROKE_WIDTH[u]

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
    lines.append(f'  <g id="veneer_tiles" stroke="{defaults.TILE_OUTLINE_COLOR}" stroke-width="{stroke_tile}">')
    for t in result.tiles:
        opacity = defaults.INTERIOR_TILE_OPACITY if t.full_interior else defaults.OVERLAP_TILE_OPACITY
        lines.append(
            f'    <path fill="{t.color}" fill-opacity="{opacity}" d="{poly_to_svg_d(t.poly)}"/>'
        )
    lines.extend([
        "  </g>",
        f'  <g id="hand_trim_guide" fill="none" stroke="{defaults.TRIM_GUIDE_COLOR}" '
        f'stroke-width="{stroke_tile}" stroke-dasharray="{defaults.TRIM_GUIDE_DASH}">',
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
    pad = defaults.PREVIEW_PADDING[u]
    stroke_cnc = defaults.CNC_STROKE_WIDTH[u]
    stroke_band = defaults.PREVIEW_BORDER_STROKE_WIDTH[u]

    lines = _svg_header(result.outer.bounds, pad, u)
    lines.extend([
        '  <defs><clipPath id="field_clip" clipPathUnits="userSpaceOnUse">',
        f'    <path d="{poly_to_svg_d(result.field)}"/>',
        '  </clipPath></defs>',
        f'  <g id="veneer_tiles" clip-path="url(#field_clip)" '
        f'stroke="{defaults.PREVIEW_TILE_OUTLINE_COLOR}" stroke-width="{stroke_band * defaults.PREVIEW_TILE_STROKE_FACTOR}">',
    ])
    for t in result.tiles:
        lines.append(
            f'    <path fill="{t.color}" fill-opacity="1.0" d="{poly_to_svg_d(t.poly)}"/>'
        )
    lines.append("  </g>")

    lines.append(f'  <g id="borders_overlay" stroke="{defaults.OUTLINE_COLOR}" stroke-width="{stroke_band}">')
    for idx, (ring, col) in enumerate(result.bands, start=1):
        for g in getattr(ring, "geoms", [ring]):
            if g.geom_type == "Polygon" and g.area > defaults.MIN_BORDER_FRAGMENT_AREA:
                lines.append(f'    <path id="border_{idx}" fill="{col}" d="{poly_to_svg_d(g)}"/>')
    lines.append("  </g>")

    lines.extend([
        f'  <g id="cnc_outline" fill="none" stroke="{defaults.OUTLINE_COLOR}" stroke-width="{stroke_cnc}">',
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