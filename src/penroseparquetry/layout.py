"""Build layouts from fully specified inputs.

LayoutSpec requires shape_kind, width, height, min_tile_edge, borders, units,
bleed_margin, ngen, seed_kind, rotation_deg, tiling_family, tile_colors,
p3_parabolic, p3_sun_highlight, p1_profiled, p1_profile_kind, edge_profile,
parabolic_intensity, parabolic_apex, p3_orientation_highlight,
p3_vertex_highlight, and p3_color_priority. Only edge_profile may be None,
meaning no shared profile; legacy profile flags can still select a profile.
All other fields must be non-null. A zero
min_tile_edge means no minimum floor. Direct callers must supply the colors
needed by their design. BorderBand requires non-null thickness and color.
"""

import math
import re
from collections.abc import Iterable
from dataclasses import dataclass, fields
from typing import Literal

from shapely.affinity import scale
from shapely.geometry import Point, Polygon, box

from . import config as defaults
from .config import P3_ORIENTATION_AND_VERTEX_COLOR_KEYS
from .edge_profiles import ProfileKind, validate_parabolic_apex, validate_parabolic_intensity
from .p1_tiling import generate_p1
from .p2_tiling import generate_p2
from .p3_tiling import generate_p3

# Resolution for curved shapes and buffering; tiny border fragments are omitted.
_SHAPE_QUAD_SEGMENTS = 128
_MIN_BORDER_FRAGMENT_AREA = 1e-7


def normalize_color(hex_color: str) -> str:
    """Validate a six-digit hex color and return it in uppercase."""
    if not isinstance(hex_color, str):
        raise ValueError("Colors must be six-digit hex values, such as #003366")
    cleaned = hex_color.strip().lstrip("#")
    if not re.fullmatch(r"[0-9a-fA-F]{6}", cleaned):
        raise ValueError("Colors must be six-digit hex values, such as #003366")
    return f"#{cleaned.upper()}"


@dataclass
class BorderBand:
    thickness: float
    color: str

    def __post_init__(self) -> None:
        for field in fields(self):
            if getattr(self, field.name) is None:
                raise ValueError(f"{field.name} cannot be None")


@dataclass
class LayoutSpec:
    shape_kind: Literal["circle", "oval", "rectangle"]
    width: float
    height: float
    min_tile_edge: float
    borders: list[BorderBand]
    units: Literal["mm", "in"]
    bleed_margin: float
    ngen: int
    seed_kind: Literal["star", "sun"]
    rotation_deg: float
    tiling_family: Literal["P3", "P2", "P1"]
    tile_colors: dict[str, str]
    p3_parabolic: bool
    p3_sun_highlight: bool
    p1_profiled: bool
    p1_profile_kind: ProfileKind
    edge_profile: ProfileKind | None
    parabolic_intensity: float
    parabolic_apex: float
    p3_orientation_highlight: bool
    p3_vertex_highlight: bool
    p3_color_priority: tuple[str, ...]

    def __post_init__(self) -> None:
        for field in fields(self):
            if field.name != "edge_profile" and getattr(self, field.name) is None:
                raise ValueError(f"{field.name} cannot be None")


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


@dataclass(frozen=True)
class TilePolygonRecord:
    vertices: tuple[tuple[float, float], ...]
    tile_kind: str
    color_role: str


def make_outer_shape(spec: LayoutSpec) -> Polygon:
    if not all(math.isfinite(value) and value > 0 for value in (spec.width, spec.height)):
        raise ValueError("Shape width and height must be finite and positive")
    if spec.shape_kind == "circle":
        return Point(0.0, 0.0).buffer(spec.width / 2.0, quad_segs=_SHAPE_QUAD_SEGMENTS)
    if spec.shape_kind == "oval":
        unit_circle = Point(0.0, 0.0).buffer(1.0, quad_segs=_SHAPE_QUAD_SEGMENTS)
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
        if not math.isfinite(band.thickness) or band.thickness < 0:
            raise ValueError("Border thickness must be finite and non-negative")
        if band.thickness == 0:
            continue
        inner = current.buffer(-band.thickness, join_style="mitre", quad_segs=_SHAPE_QUAD_SEGMENTS)
        if inner.is_empty or inner.area <= 0:
            raise ValueError("Border thickness consumed the entire shape")
        ring = current.difference(inner)
        bands.append((ring, normalize_color(band.color)))
        current = inner

    bleed = spec.bleed_margin
    bleed_zone = current.buffer(bleed, join_style="mitre", quad_segs=_SHAPE_QUAD_SEGMENTS) if bleed > 0 else current
    return outer, bands, current, bleed_zone


def resolve_min_tile_edge(spec: LayoutSpec) -> float:
    """Validate the minimum tile edge in the selected units."""
    floor_edge = spec.min_tile_edge
    if not math.isfinite(floor_edge) or floor_edge < 0:
        raise ValueError("min_tile_edge must be finite and non-negative")
    return floor_edge


def _build_tile_pieces(
    raw_tiles: Iterable[TilePolygonRecord],
    colors: dict[str, str],
    field: Polygon,
    bleed_zone: Polygon,
) -> tuple[list[TilePiece], int, int]:
    pieces: list[TilePiece] = []
    interior_count = 0
    overlap_count = 0
    for tile in raw_tiles:
        poly = Polygon(tile.vertices)
        if poly.is_empty or not poly.intersects(bleed_zone):
            continue
        try:
            color = normalize_color(colors[tile.color_role])
        except KeyError as exc:
            raise ValueError(f"Missing color for tile type {tile.color_role}") from exc
        is_full_interior = poly.within(field)
        if is_full_interior:
            interior_count += 1
        else:
            overlap_count += 1
        pieces.append(TilePiece(tile.tile_kind, color, poly, is_full_interior))
    return pieces, interior_count, overlap_count


def _record_from_polygon(
    tile_kind: str,
    poly: Polygon,
    color_role: str | None = None,
) -> TilePolygonRecord:
    return TilePolygonRecord(
        vertices=tuple((x, y) for x, y in poly.exterior.coords[:-1]),
        tile_kind=tile_kind,
        color_role=color_role if color_role is not None else tile_kind,
    )


def _base_kind_for_p3(color_role: str) -> str:
    if color_role.startswith("p3_thick"):
        return "p3_thick"
    if color_role.startswith("p3_thin"):
        return "p3_thin"
    raise ValueError(f"Unknown P3 tile kind {color_role}")


def generate_p3_tiles(spec: LayoutSpec, field: Polygon, bleed_zone: Polygon):
    required = ["p3_thick", "p3_thin"]
    if spec.p3_sun_highlight:
        required.extend(("p3_thick_sun_white", "p3_thick_sun_black"))
    missing = [key for key in required if key not in spec.tile_colors]
    if missing:
        raise ValueError(f"Missing P3 colors: {', '.join(missing)}")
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
    generated, effective_edge, effective_ngen = generate_p3(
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
    raw_tiles = [
        _record_from_polygon(_base_kind_for_p3(color_role), polygon, color_role)
        for color_role, polygon in generated
    ]
    pieces, interior_count, overlap_count = _build_tile_pieces(
        raw_tiles,
        {
            **{key: spec.tile_colors[key] for key in required},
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
    generators = {
        "P3": generate_p3_tiles,
        "P2": generate_p2_tiles,
        "P1": generate_p1_tiles,
    }
    try:
        tiles, interior_count, overlap_count, eff_edge, eff_ngen = generators[spec.tiling_family](
            spec, field, bleed_zone
        )
    except KeyError as exc:
        raise ValueError(f"Unsupported tiling_family: {spec.tiling_family}") from exc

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
            if g.geom_type == "Polygon" and g.area > _MIN_BORDER_FRAGMENT_AREA:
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
            if g.geom_type == "Polygon" and g.area > _MIN_BORDER_FRAGMENT_AREA:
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
    generated, effective_edge, effective_generations = generate_p1(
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
    raw_tiles = [_record_from_polygon(kind, polygon) for kind, polygon in generated]

    pieces, interior_count, overlap_count = _build_tile_pieces(
        raw_tiles, spec.tile_colors, field, bleed_zone
    )
    return pieces, interior_count, overlap_count, effective_edge, effective_generations


def generate_p2_tiles(spec: LayoutSpec, field: Polygon, bleed_zone: Polygon):
    max_r = max(math.hypot(x, y) for x, y in bleed_zone.exterior.coords)
    generated, effective_edge, effective_generations = generate_p2(
        min_edge=resolve_min_tile_edge(spec),
        target_radius=max_r,
        ngen=spec.ngen,
        seed_kind=spec.seed_kind,
        rotation_deg=spec.rotation_deg,
        profile_kind=spec.edge_profile,
        parabolic_intensity=spec.parabolic_intensity,
        parabolic_apex=spec.parabolic_apex,
    )
    raw_tiles = [_record_from_polygon(kind, polygon) for kind, polygon in generated]
    pieces, interior_count, overlap_count = _build_tile_pieces(
        raw_tiles, spec.tile_colors, field, bleed_zone
    )
    return pieces, interior_count, overlap_count, effective_edge, effective_generations