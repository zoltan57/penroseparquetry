from __future__ import annotations

"""Typed application settings, preset loading, and layout adaptation."""

import math
import tomllib
from pathlib import Path
from typing import TYPE_CHECKING, Any, Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator
import tomli_w

if TYPE_CHECKING:
    from .layout import LayoutSpec


DEFAULT_SHAPE = "circle"
DEFAULT_WIDTH = 560.0
DEFAULT_HEIGHT = None
DEFAULT_UNITS = "mm"
DEFAULT_BLEED = None
DEFAULT_BLEED_MM = 10.0
DEFAULT_BLEED_IN = 0.375
DEFAULT_BORDER_COLOR = "#003300"
DEFAULT_BORDERS: tuple[tuple[float, str], ...] = (
    (25.4, DEFAULT_BORDER_COLOR),
    (6.35, DEFAULT_BORDER_COLOR),
)
DEFAULT_GENERATIONS = 5
DEFAULT_MIN_TILE_EDGE = 25.4
NO_MINIMUM_TILE_EDGE = 0.0
DEFAULT_SEED = "star"
DEFAULT_ROTATION_DEGREES = 0.0
DEFAULT_TILING_FAMILY = "P3"
DEFAULT_EDGE_PROFILE = "straight"
DEFAULT_PARABOLIC_INTENSITY = 100.0
DEFAULT_PARABOLIC_APEX = 40.0
DEFAULT_OUTPUT_DIRECTORY = "images"
DEFAULT_TILE_COLORS = {
    "p3_thick": "#003366",
    "p3_thin": "#FFFF00",
    "p3_thick_sun_white": "#FFCC00",
    "p3_thick_sun_black": "#CC3333",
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
    "p2_kite": "#003366",
    "p2_dart": "#FFCC00",
    "p1_pentagon_a": "#003366",
    "p1_pentagon_b": "#336699",
    "p1_pentagon_c": "#6699CC",
    "p1_star": "#CC3333",
    "p1_boat": "#FFCC00",
    "p1_diamond": "#FF9900",
}
P3_ORIENTATION_AND_VERTEX_COLOR_KEYS = tuple(
    key for key in DEFAULT_TILE_COLORS if key.startswith(("p3_orientation_", "p3_vertex_"))
)
P3_COLOR_RULES = ("sun", "orientation", "vertex")
DEFAULT_P3_SUN_HIGHLIGHT = True
DEFAULT_P3_ORIENTATION_HIGHLIGHT = False
DEFAULT_P3_VERTEX_HIGHLIGHT = False
DEFAULT_P3_PARABOLIC = False
DEFAULT_P1_PROFILED = False
DEFAULT_P1_PROFILE_KIND = "spike"
PROFILE_KINDS = ("parabolic", "spike", "puzzle", "spikes-and-arcs")
MAX_TILES = 20_000
MAX_BORDERS = 3
COVERAGE_QUAD_SEGMENTS = 64
COORDINATE_GRID_RATIO = 1e-9
TILE_KEY_DECIMALS = 7
COVERAGE_AREA_TOLERANCE = 1e-8
OVERLAP_AREA_TOLERANCE = 1e-10
COVERAGE_SCALE_MARGIN = 1e-8
PARABOLIC_SEGMENTS = 32
MIN_PARABOLIC_INTENSITY = -225.0
MAX_PARABOLIC_INTENSITY = 225.0
MIN_PARABOLIC_APEX = 25.0
MAX_PARABOLIC_APEX = 75.0
SVG_PADDING = {"mm": 10.0, "in": 0.25}
PREVIEW_PADDING = {"mm": 20.0, "in": 0.75}
CNC_STROKE_WIDTH = {"mm": 0.4, "in": 0.015}
TILE_STROKE_WIDTH = {"mm": 0.2, "in": 0.008}
PREVIEW_BORDER_STROKE_WIDTH = {"mm": 0.25, "in": 0.010}
PREVIEW_TILE_STROKE_FACTOR = 0.8
INTERIOR_TILE_OPACITY = 1.0
OVERLAP_TILE_OPACITY = 0.65
OUTLINE_COLOR = "#000000"
TILE_OUTLINE_COLOR = "#222222"
PREVIEW_TILE_OUTLINE_COLOR = "#111111"
TRIM_GUIDE_COLOR = "#CC0000"
INNER_TRIM_COLOR = "#666666"
TRIM_GUIDE_DASH = "3,2"
INNER_TRIM_DASH = "2,2"
DEFAULT_PREVIEW_VIEW = "combined"
DASHBOARD_PORT = 0
DASHBOARD_HOST = "127.0.0.1"
DASHBOARD_MAX_BODY_BYTES = 128 * 1024
DASHBOARD_MAX_PNG_BYTES = 64 * 1024 * 1024
PREVIEW_DEBOUNCE_SECONDS = 0.3
PREVIEW_ZOOM_IN_FACTOR = 0.8
PREVIEW_ZOOM_OUT_FACTOR = 1.25
DEFAULT_BORDER_WIDTH = 0.0

ProfileKind = Literal["parabolic", "spike", "puzzle", "spikes-and-arcs"]


def validate_parabolic_intensity(intensity: float) -> None:
    if not math.isfinite(intensity) or not MIN_PARABOLIC_INTENSITY <= intensity <= MAX_PARABOLIC_INTENSITY:
        raise ValueError(
            f"Parabolic intensity must be between {MIN_PARABOLIC_INTENSITY:g} "
            f"and {MAX_PARABOLIC_INTENSITY:g} percent"
        )


def validate_parabolic_apex(apex: float) -> None:
    if not math.isfinite(apex) or not MIN_PARABOLIC_APEX <= apex <= MAX_PARABOLIC_APEX:
        raise ValueError(
            f"Parabolic apex position must be between {MIN_PARABOLIC_APEX:g} "
            f"and {MAX_PARABOLIC_APEX:g} percent"
        )


def validate_color_priority(priority: tuple[str, ...]) -> None:
    if len(priority) != len(P3_COLOR_RULES) or set(priority) != set(P3_COLOR_RULES):
        raise ValueError("P3 color priority must contain sun, orientation, and vertex exactly once")


class BorderOptions(BaseModel):
    model_config = ConfigDict(extra="forbid")

    thickness: float
    color: str


class LayoutOptions(BaseModel):
    model_config = ConfigDict(extra="forbid")

    shape: Literal["circle", "oval", "rectangle"] = DEFAULT_SHAPE
    width: float = DEFAULT_WIDTH
    height: float | None = DEFAULT_HEIGHT
    units: Literal["mm", "in"] = DEFAULT_UNITS
    bleed: float | None = DEFAULT_BLEED
    ngen: int = DEFAULT_GENERATIONS
    min_tile_edge: float = DEFAULT_MIN_TILE_EDGE
    seed: Literal["star", "sun"] = DEFAULT_SEED
    rotate: float = DEFAULT_ROTATION_DEGREES
    tiling_family: Literal["P3", "P2", "P1"] = DEFAULT_TILING_FAMILY
    edge_profile: str = DEFAULT_EDGE_PROFILE
    p3_parabolic: bool = DEFAULT_P3_PARABOLIC
    p1_profiled: bool = DEFAULT_P1_PROFILED
    p1_profile_kind: ProfileKind = DEFAULT_P1_PROFILE_KIND
    parabolic_intensity: float = DEFAULT_PARABOLIC_INTENSITY
    parabolic_apex: float = DEFAULT_PARABOLIC_APEX
    borders: list[BorderOptions] = Field(default_factory=lambda: [
        BorderOptions(thickness=thickness, color=color)
        for thickness, color in DEFAULT_BORDERS
    ])

    @field_validator("edge_profile")
    @classmethod
    def _validate_edge_profile(cls, value: str) -> str:
        profile = value.lower()
        if profile not in ("straight", *PROFILE_KINDS):
            raise ValueError("Edge profile must be straight, parabolic, spike, puzzle, or spikes-and-arcs")
        return profile

    @field_validator("tiling_family")
    @classmethod
    def _normalize_family(cls, value: str) -> str:
        return value.upper()


class OutputOptions(BaseModel):
    model_config = ConfigDict(extra="forbid")

    out_dir: Path = Path(DEFAULT_OUTPUT_DIRECTORY)


class P3Options(BaseModel):
    model_config = ConfigDict(extra="forbid")

    thick_color: str = DEFAULT_TILE_COLORS["p3_thick"]
    thin_color: str = DEFAULT_TILE_COLORS["p3_thin"]
    sun_highlight: bool = DEFAULT_P3_SUN_HIGHLIGHT
    sun_white_color: str = DEFAULT_TILE_COLORS["p3_thick_sun_white"]
    sun_black_color: str = DEFAULT_TILE_COLORS["p3_thick_sun_black"]
    orientation_highlight: bool = DEFAULT_P3_ORIENTATION_HIGHLIGHT
    vertex_highlight: bool = DEFAULT_P3_VERTEX_HIGHLIGHT
    color_priority: str = ",".join(P3_COLOR_RULES)
    orientation_1_color: str = DEFAULT_TILE_COLORS["p3_orientation_1"]
    orientation_2_color: str = DEFAULT_TILE_COLORS["p3_orientation_2"]
    orientation_3_color: str = DEFAULT_TILE_COLORS["p3_orientation_3"]
    orientation_4_color: str = DEFAULT_TILE_COLORS["p3_orientation_4"]
    orientation_5_color: str = DEFAULT_TILE_COLORS["p3_orientation_5"]
    vertex_3_color: str = DEFAULT_TILE_COLORS["p3_vertex_3"]
    vertex_4_color: str = DEFAULT_TILE_COLORS["p3_vertex_4"]
    vertex_5_color: str = DEFAULT_TILE_COLORS["p3_vertex_5"]
    vertex_6_color: str = DEFAULT_TILE_COLORS["p3_vertex_6"]
    vertex_7_color: str = DEFAULT_TILE_COLORS["p3_vertex_7"]

    @field_validator("color_priority")
    @classmethod
    def _validate_color_priority(cls, value: str) -> str:
        priority = tuple(part.strip() for part in value.split(","))
        validate_color_priority(priority)
        return ",".join(priority)


class P2Options(BaseModel):
    model_config = ConfigDict(extra="forbid")

    kite_color: str = DEFAULT_TILE_COLORS["p2_kite"]
    dart_color: str = DEFAULT_TILE_COLORS["p2_dart"]


class P1Options(BaseModel):
    model_config = ConfigDict(extra="forbid")

    pentagon_a_color: str = DEFAULT_TILE_COLORS["p1_pentagon_a"]
    pentagon_b_color: str = DEFAULT_TILE_COLORS["p1_pentagon_b"]
    pentagon_c_color: str = DEFAULT_TILE_COLORS["p1_pentagon_c"]
    star_color: str = DEFAULT_TILE_COLORS["p1_star"]
    boat_color: str = DEFAULT_TILE_COLORS["p1_boat"]
    diamond_color: str = DEFAULT_TILE_COLORS["p1_diamond"]


class ParquetryPreset(BaseModel):
    model_config = ConfigDict(extra="forbid")

    layout: LayoutOptions = Field(default_factory=LayoutOptions)
    output: OutputOptions = Field(default_factory=OutputOptions)
    p1: P1Options = Field(default_factory=P1Options)
    p2: P2Options = Field(default_factory=P2Options)
    p3: P3Options = Field(default_factory=P3Options)


class ParquetrySettings(ParquetryPreset):
    pass


def _flatten_settings(settings: ParquetrySettings | ParquetryPreset) -> dict[str, Any]:
    from .layout import BorderBand

    layout = settings.layout
    p1 = settings.p1
    p2 = settings.p2
    p3 = settings.p3
    output = settings.output
    return {
        "tiling_family": layout.tiling_family,
        "edge_profile": layout.edge_profile,
        "p3_parabolic": layout.p3_parabolic,
        "p1_profiled": layout.p1_profiled,
        "p1_profile_kind": layout.p1_profile_kind,
        "parabolic_intensity": layout.parabolic_intensity,
        "parabolic_apex": layout.parabolic_apex,
        "shape": layout.shape,
        "width": layout.width,
        "height": layout.height,
        "units": layout.units,
        "borders": [
            BorderBand(thickness=entry.thickness, color=entry.color)
            for entry in layout.borders
        ],
        "bleed": layout.bleed,
        "ngen": layout.ngen,
        "min_tile_edge": layout.min_tile_edge,
        "seed": layout.seed,
        "rotate": layout.rotate,
        "p3_sun_highlight": p3.sun_highlight,
        "p3_orientation_highlight": p3.orientation_highlight,
        "p3_vertex_highlight": p3.vertex_highlight,
        "p3_color_priority": p3.color_priority,
        "thick_color": p3.thick_color,
        "thin_color": p3.thin_color,
        "sun_white_color": p3.sun_white_color,
        "sun_black_color": p3.sun_black_color,
        "orientation_1_color": p3.orientation_1_color,
        "orientation_2_color": p3.orientation_2_color,
        "orientation_3_color": p3.orientation_3_color,
        "orientation_4_color": p3.orientation_4_color,
        "orientation_5_color": p3.orientation_5_color,
        "vertex_3_color": p3.vertex_3_color,
        "vertex_4_color": p3.vertex_4_color,
        "vertex_5_color": p3.vertex_5_color,
        "vertex_6_color": p3.vertex_6_color,
        "vertex_7_color": p3.vertex_7_color,
        "kite_color": p2.kite_color,
        "dart_color": p2.dart_color,
        "pentagon_a_color": p1.pentagon_a_color,
        "pentagon_b_color": p1.pentagon_b_color,
        "pentagon_c_color": p1.pentagon_c_color,
        "star_color": p1.star_color,
        "boat_color": p1.boat_color,
        "diamond_color": p1.diamond_color,
        "out_dir": output.out_dir,
    }


def _read_preset(preset_path: Path | None) -> dict[str, Any]:
    if preset_path is None:
        return {}
    if not preset_path.exists():
        raise FileNotFoundError(f"Preset file not found: {preset_path}")
    try:
        with preset_path.open("rb") as file:
            parsed = tomllib.load(file)
    except tomllib.TOMLDecodeError as exc:
        raise ValueError(f"Invalid TOML preset in {preset_path.name}: {exc}") from exc
    if not isinstance(parsed, dict):
        raise ValueError(f"Invalid TOML preset in {preset_path.name}: expected a table at the root")
    return parsed


def _deep_merge(base: dict[str, Any], overrides: dict[str, Any]) -> dict[str, Any]:
    merged = dict(base)
    for key, value in overrides.items():
        existing = merged.get(key)
        if isinstance(existing, dict) and isinstance(value, dict):
            merged[key] = _deep_merge(existing, value)
        else:
            merged[key] = value
    return merged


def load_preset(preset_path: Path | None) -> dict[str, Any]:
    """Load a TOML preset with model defaults, without applying environment values."""
    parsed = _read_preset(preset_path)
    if not parsed:
        return default_settings()
    try:
        preset = ParquetryPreset.model_validate(parsed)
    except ValidationError as exc:
        raise ValueError(f"Invalid preset values in {preset_path.name}: {exc}") from exc
    return _flatten_settings(preset)


def resolve_settings(
    preset_path: Path | None,
    overrides: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Resolve explicit overrides and optional preset into flat validated settings."""
    preset_data = _read_preset(preset_path)
    try:
        if preset_data:
            preset = ParquetryPreset.model_validate(preset_data)
            preset_data = preset.model_dump(mode="python", exclude_unset=True)
        merged = _deep_merge(preset_data, overrides or {})
        settings = ParquetrySettings(**merged)
    except ValidationError as exc:
        source = preset_path.name if preset_path is not None else "settings"
        raise ValueError(f"Invalid preset values in {source}: {exc}") from exc
    return _flatten_settings(settings)


def default_settings() -> dict[str, Any]:
    """Return the built-in settings without environment or preset overrides."""
    return _flatten_settings(ParquetryPreset())


def create_layout_spec(overrides: dict[str, Any] | None = None) -> LayoutSpec:
    """Resolve Python API overrides; an omitted minimum edge means no floor."""
    if overrides is not None and not isinstance(overrides, dict):
        raise ValueError("Overrides must be an object")
    api_defaults = {"layout": {"min_tile_edge": NO_MINIMUM_TILE_EDGE}}
    merged = _deep_merge(api_defaults, overrides if overrides is not None else {})
    return layout_spec_from_settings(resolve_settings(None, merged))


def layout_spec_from_settings(settings: dict[str, Any]) -> LayoutSpec:
    from .layout import LayoutSpec

    priority = tuple(part.strip() for part in settings["p3_color_priority"].split(","))
    validate_color_priority(priority)
    profile = settings["edge_profile"]
    if profile not in ("straight", *PROFILE_KINDS):
        raise ValueError("Edge profile must be straight, parabolic, spike, puzzle, or spikes-and-arcs")
    intensity = float(settings["parabolic_intensity"])
    validate_parabolic_intensity(intensity)
    apex = float(settings["parabolic_apex"])
    validate_parabolic_apex(apex)
    units = settings["units"]
    width = float(settings["width"])
    height = float(settings["height"]) if settings["height"] is not None else width
    bleed = (
        float(settings["bleed"])
        if settings["bleed"] is not None
        else (DEFAULT_BLEED_MM if units == "mm" else DEFAULT_BLEED_IN)
    )
    borders = list(settings["borders"])
    return LayoutSpec(
        shape_kind=settings["shape"],
        width=width,
        height=height,
        borders=borders,
        units=units,
        bleed_margin=bleed,
        ngen=int(settings["ngen"]),
        min_tile_edge=(
            float(settings["min_tile_edge"])
            if settings["min_tile_edge"] is not None else LayoutOptions().min_tile_edge
        ),
        seed_kind=settings["seed"],
        rotation_deg=float(settings["rotate"]),
        tiling_family=settings["tiling_family"],
        edge_profile=None if profile == "straight" else profile,
        parabolic_intensity=intensity,
        parabolic_apex=apex,
        tile_colors={
            "p3_thick": settings["thick_color"],
            "p3_thin": settings["thin_color"],
            "p3_thick_sun_white": settings["sun_white_color"],
            "p3_thick_sun_black": settings["sun_black_color"],
            **{
                key: settings[f"{key.removeprefix('p3_')}_color"]
                for key in P3_ORIENTATION_AND_VERTEX_COLOR_KEYS
            },
            "p2_kite": settings["kite_color"],
            "p2_dart": settings["dart_color"],
            "p1_pentagon_a": settings["pentagon_a_color"],
            "p1_pentagon_b": settings["pentagon_b_color"],
            "p1_pentagon_c": settings["pentagon_c_color"],
            "p1_star": settings["star_color"],
            "p1_boat": settings["boat_color"],
            "p1_diamond": settings["diamond_color"],
        },
        p3_sun_highlight=bool(settings["p3_sun_highlight"]),
        p3_orientation_highlight=bool(settings["p3_orientation_highlight"]),
        p3_vertex_highlight=bool(settings["p3_vertex_highlight"]),
        p3_color_priority=priority,
        p3_parabolic=settings["p3_parabolic"],
        p1_profiled=settings["p1_profiled"],
        p1_profile_kind=settings["p1_profile_kind"],
    )


def export_preset_text(values: dict[str, Any], spec: LayoutSpec) -> str:
    """Serialize the resolved settings used to render a design."""
    preset = {
        "layout": {
            "shape": spec.shape_kind, "width": spec.width, "height": spec.height,
            "units": spec.units, "bleed": spec.bleed_margin,
            "min_tile_edge": spec.min_tile_edge, "ngen": spec.ngen,
            "seed": spec.seed_kind, "rotate": spec.rotation_deg,
            "tiling_family": spec.tiling_family, "edge_profile": spec.edge_profile or "straight",
            "p3_parabolic": spec.p3_parabolic, "p1_profiled": spec.p1_profiled,
            "p1_profile_kind": spec.p1_profile_kind,
            "parabolic_intensity": spec.parabolic_intensity, "parabolic_apex": spec.parabolic_apex,
            "borders": [
                {"thickness": border.thickness, "color": border.color} for border in spec.borders
            ],
        },
        "output": {"out_dir": str(values["out_dir"])},
        "p3": {
            "thick_color": values["thick_color"], "thin_color": values["thin_color"],
            "sun_highlight": values["p3_sun_highlight"],
            "sun_white_color": values["sun_white_color"], "sun_black_color": values["sun_black_color"],
            "orientation_highlight": values["p3_orientation_highlight"],
            "vertex_highlight": values["p3_vertex_highlight"],
            "color_priority": values["p3_color_priority"],
            **{
                f"{key.removeprefix('p3_')}_color": values[f"{key.removeprefix('p3_')}_color"]
                for key in P3_ORIENTATION_AND_VERTEX_COLOR_KEYS
            },
        },
        "p2": {"kite_color": values["kite_color"], "dart_color": values["dart_color"]},
        "p1": {
            f"{name}_color": values[f"{name}_color"]
            for name in ("pentagon_a", "pentagon_b", "pentagon_c", "star", "boat", "diamond")
        },
    }
    validated = ParquetryPreset.model_validate(preset)
    return tomli_w.dumps(validated.model_dump(mode="json", exclude_none=True))
