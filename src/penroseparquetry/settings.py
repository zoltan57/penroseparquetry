"""Typed application settings, preset loading, and layout adaptation."""

import re
import tomllib
from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator
from . import config as defaults
from .config import DEFAULT_TILE_COLORS, P3_ORIENTATION_AND_VERTEX_COLOR_KEYS
from .edge_profiles import PROFILE_KINDS, validate_parabolic_apex, validate_parabolic_intensity
from .layout import BorderBand, LayoutSpec
from .p3_tiling import P3_COLOR_RULES, validate_color_priority


class BorderOptions(BaseModel):
    model_config = ConfigDict(extra="forbid")

    thickness: float
    color: str


class LayoutOptions(BaseModel):
    model_config = ConfigDict(extra="forbid")

    shape: Literal["circle", "oval", "rectangle"] = defaults.DEFAULT_SHAPE
    width: float = defaults.DEFAULT_WIDTH
    height: float | None = defaults.DEFAULT_HEIGHT
    units: Literal["mm", "in"] = defaults.DEFAULT_UNITS
    bleed: float | None = defaults.DEFAULT_BLEED
    ngen: int = defaults.DEFAULT_GENERATIONS
    min_tile_edge: float = defaults.DEFAULT_MIN_TILE_EDGE
    seed: Literal["star", "sun"] = defaults.DEFAULT_SEED
    rotate: float = defaults.DEFAULT_ROTATION_DEGREES
    tiling_family: Literal["P3", "P2", "P1"] = defaults.DEFAULT_TILING_FAMILY
    edge_profile: str = defaults.DEFAULT_EDGE_PROFILE
    parabolic_intensity: float = defaults.DEFAULT_PARABOLIC_INTENSITY
    parabolic_apex: float = defaults.DEFAULT_PARABOLIC_APEX
    borders: list[BorderOptions] = Field(default_factory=lambda: [
        BorderOptions(thickness=thickness, color=color)
        for thickness, color in defaults.DEFAULT_BORDERS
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

    out_dir: Path = Path(defaults.DEFAULT_OUTPUT_DIRECTORY)
    prefix: str | None = defaults.DEFAULT_FILENAME_PREFIX


class P3Options(BaseModel):
    model_config = ConfigDict(extra="forbid")

    thick_color: str = DEFAULT_TILE_COLORS["p3_thick"]
    thin_color: str = DEFAULT_TILE_COLORS["p3_thin"]
    sun_highlight: bool = defaults.DEFAULT_P3_SUN_HIGHLIGHT
    sun_white_color: str = DEFAULT_TILE_COLORS["p3_thick_sun_white"]
    sun_black_color: str = DEFAULT_TILE_COLORS["p3_thick_sun_black"]
    orientation_highlight: bool = defaults.DEFAULT_P3_ORIENTATION_HIGHLIGHT
    vertex_highlight: bool = defaults.DEFAULT_P3_VERTEX_HIGHLIGHT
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
    layout = settings.layout
    p1 = settings.p1
    p2 = settings.p2
    p3 = settings.p3
    output = settings.output
    return {
        "tiling_family": layout.tiling_family,
        "edge_profile": layout.edge_profile,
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
        "prefix": output.prefix,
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
    api_defaults = {"layout": {"min_tile_edge": defaults.NO_MINIMUM_TILE_EDGE}}
    merged = _deep_merge(api_defaults, overrides if overrides is not None else {})
    return layout_spec_from_settings(resolve_settings(None, merged))


def layout_spec_from_settings(settings: dict[str, Any]) -> LayoutSpec:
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
        else (defaults.DEFAULT_BLEED_MM if units == "mm" else defaults.DEFAULT_BLEED_IN)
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
        p3_parabolic=defaults.DEFAULT_P3_PARABOLIC,
        p1_profiled=defaults.DEFAULT_P1_PROFILED,
        p1_profile_kind=defaults.DEFAULT_P1_PROFILE_KIND,
    )


def resolve_filename_prefix(
    template: str, values: dict[str, Any], spec: LayoutSpec
) -> str:
    """Expand requested configuration values into a portable filename prefix."""
    macros = {key: value for key, value in values.items() if key not in ("prefix", "borders")}
    macros.update(
        width=spec.width,
        height=spec.height,
        bleed=spec.bleed_margin,
        min_tile_edge=spec.min_tile_edge,
    )
    for index in range(3):
        if index < len(spec.borders):
            band = spec.borders[index]
            thickness = str(band.thickness).removesuffix(".0")
            macros[f"border_{index + 1}"] = f"{thickness}:{band.color}"
        else:
            macros[f"border_{index + 1}"] = ""

    def expand(match: re.Match[str]) -> str:
        name = match.group(1)
        if name not in macros:
            raise ValueError(f"Unknown filename prefix macro: [{name}]")
        raw_value = macros[name]
        value = str(raw_value).removesuffix(".0") if isinstance(raw_value, float) else str(raw_value)
        return re.sub(r'[<>:"/\\|?*\[\]\x00-\x1f]', "_", value)

    if re.search(r'[<>:"/\\|?*\x00-\x1f]', template):
        raise ValueError("Filename prefix cannot contain path separators or invalid filename characters")
    remaining = re.sub(r"\[[a-zA-Z_][a-zA-Z_0-9]*\]", "", template)
    if "[" in remaining or "]" in remaining:
        raise ValueError("Invalid filename prefix macro; use [parameter_name]")
    prefix = re.sub(r"\[([a-zA-Z_][a-zA-Z_0-9]*)\]", expand, template)
    if not prefix or not prefix.strip():
        raise ValueError("Filename prefix cannot be empty after expanding macros")
    return prefix


def resolve_output_prefix(template: str, values: dict[str, Any], spec: LayoutSpec) -> str:
    prefix = resolve_filename_prefix(template, values, spec)
    if spec.p3_parabolic:
        return prefix + "_parabolic"
    if spec.p1_profiled:
        suffix = "" if spec.p1_profile_kind == "spike" else f"_{spec.p1_profile_kind}"
        return prefix + "_profiled" + suffix
    if spec.edge_profile is not None:
        return prefix + f"_profiled_{spec.edge_profile}"
    return prefix
