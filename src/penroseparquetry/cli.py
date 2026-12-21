import argparse
import re
import tomllib
from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

from .edge_profiles import PROFILE_KINDS, validate_parabolic_apex, validate_parabolic_intensity
from .layout import (
    BorderBand,
    LayoutSpec,
    P3_EXTRA_COLORS,
    build_layout,
    default_min_edge,
    resolve_min_tile_edge,
    write_borders_svg,
    write_combined_preview_svg,
    write_tiles_bleed_svg,
)
from .p3_tiling import P3_COLOR_RULES, validate_color_priority


class BorderOptions(BaseModel):
    model_config = ConfigDict(extra="forbid")

    thickness: float
    color: str


class LayoutOptions(BaseModel):
    model_config = ConfigDict(extra="forbid")

    shape: Literal["circle", "oval", "rectangle"] = "rectangle"
    width: float = 406.4
    height: float | None = None
    units: Literal["mm", "in"] = "mm"
    bleed: float | None = None
    ngen: int = 5
    min_tile_edge: float | None = None
    seed: Literal["star", "sun"] = "star"
    rotate: float = 0.0
    tiling_family: Literal["P3", "P2", "P1"] = "P3"
    edge_profile: str = "straight"
    parabolic_intensity: float = 100.0
    parabolic_apex: float = 30.0
    borders: list[BorderOptions] = Field(default_factory=list)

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

    out_dir: Path = Path("images")
    prefix: str | None = None


class P3Options(BaseModel):
    model_config = ConfigDict(extra="forbid")

    thick_color: str = "#003366"
    thin_color: str = "#FFFF00"
    sun_highlight: bool = False
    sun_white_color: str = "#FFCC00"
    sun_black_color: str = "#CC3333"
    orientation_highlight: bool = False
    vertex_highlight: bool = False
    color_priority: str = ",".join(P3_COLOR_RULES)
    orientation_1_color: str = P3_EXTRA_COLORS["p3_orientation_1"]
    orientation_2_color: str = P3_EXTRA_COLORS["p3_orientation_2"]
    orientation_3_color: str = P3_EXTRA_COLORS["p3_orientation_3"]
    orientation_4_color: str = P3_EXTRA_COLORS["p3_orientation_4"]
    orientation_5_color: str = P3_EXTRA_COLORS["p3_orientation_5"]
    vertex_3_color: str = P3_EXTRA_COLORS["p3_vertex_3"]
    vertex_4_color: str = P3_EXTRA_COLORS["p3_vertex_4"]
    vertex_5_color: str = P3_EXTRA_COLORS["p3_vertex_5"]
    vertex_6_color: str = P3_EXTRA_COLORS["p3_vertex_6"]
    vertex_7_color: str = P3_EXTRA_COLORS["p3_vertex_7"]

    @field_validator("color_priority")
    @classmethod
    def _validate_color_priority(cls, value: str) -> str:
        priority = tuple(part.strip() for part in value.split(","))
        validate_color_priority(priority)
        return ",".join(priority)


class P2Options(BaseModel):
    model_config = ConfigDict(extra="forbid")

    kite_color: str = "#003366"
    dart_color: str = "#FFCC00"


class P1Options(BaseModel):
    model_config = ConfigDict(extra="forbid")

    pentagon_a_color: str = "#003366"
    pentagon_b_color: str = "#336699"
    pentagon_c_color: str = "#6699CC"
    star_color: str = "#CC3333"
    boat_color: str = "#FFCC00"
    diamond_color: str = "#FF9900"


class ParquetryPreset(BaseModel):
    model_config = ConfigDict(extra="forbid")

    layout: LayoutOptions = Field(default_factory=LayoutOptions)
    output: OutputOptions = Field(default_factory=OutputOptions)
    p1: P1Options = Field(default_factory=P1Options)
    p2: P2Options = Field(default_factory=P2Options)
    p3: P3Options = Field(default_factory=P3Options)


class ParquetrySettings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="PARQUETRY_",
        env_nested_delimiter="__",
        case_sensitive=False,
        extra="forbid",
    )

    layout: LayoutOptions = Field(default_factory=LayoutOptions)
    output: OutputOptions = Field(default_factory=OutputOptions)
    p1: P1Options = Field(default_factory=P1Options)
    p2: P2Options = Field(default_factory=P2Options)
    p3: P3Options = Field(default_factory=P3Options)


def parse_border(value: str) -> BorderBand:
    """Parse 'thickness:hex_color' (e.g. '25.4:#003300' or '0.5:#FF6600')."""
    if ":" not in value:
        raise argparse.ArgumentTypeError(
            f"Border must be formatted as 'thickness:hex_color', got {value!r}"
        )
    thick_str, color_str = value.split(":", 1)
    try:
        thickness = float(thick_str)
    except ValueError as exc:
        raise argparse.ArgumentTypeError(f"Invalid border thickness: {thick_str!r}") from exc
    return BorderBand(thickness=thickness, color=color_str)


def resolve_filename_prefix(
    template: str, values: dict[str, Any], spec: LayoutSpec
) -> str:
    """Expand requested configuration values into a portable filename prefix."""
    macros = {key: value for key, value in values.items() if key not in ("prefix", "borders")}
    macros.update(
        width=spec.width,
        height=spec.height,
        bleed=spec.bleed_margin,
        min_tile_edge=(
            spec.min_tile_edge if spec.min_tile_edge is not None else default_min_edge(spec.units)
        ),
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


def _set_path(target: dict[str, Any], path: tuple[str, ...], value: Any) -> None:
    current = target
    for key in path[:-1]:
        existing = current.get(key)
        if not isinstance(existing, dict):
            existing = {}
            current[key] = existing
        current = existing
    current[path[-1]] = value


def _deep_merge(base: dict[str, Any], overrides: dict[str, Any]) -> dict[str, Any]:
    merged = dict(base)
    for key, value in overrides.items():
        existing = merged.get(key)
        if isinstance(existing, dict) and isinstance(value, dict):
            merged[key] = _deep_merge(existing, value)
        else:
            merged[key] = value
    return merged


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
        "borders": [BorderBand(thickness=entry.thickness, color=entry.color) for entry in layout.borders],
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


def _load_preset_data(preset_path: Path | None) -> dict[str, Any]:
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


def load_cfg(cfg_path: Path | None) -> dict[str, Any]:
    parsed = _load_preset_data(cfg_path)
    if not parsed:
        return {}
    try:
        preset = ParquetryPreset.model_validate(parsed)
    except ValidationError as exc:
        raise ValueError(f"Invalid preset values in {cfg_path.name}: {exc}") from exc
    return _flatten_settings(preset)


def _build_cli_overrides(args: argparse.Namespace) -> dict[str, Any]:
    overrides: dict[str, Any] = {}
    path_map: dict[str, tuple[str, ...]] = {
        "tiling_family": ("layout", "tiling_family"),
        "shape": ("layout", "shape"),
        "width": ("layout", "width"),
        "height": ("layout", "height"),
        "units": ("layout", "units"),
        "bleed": ("layout", "bleed"),
        "ngen": ("layout", "ngen"),
        "min_tile_edge": ("layout", "min_tile_edge"),
        "seed": ("layout", "seed"),
        "rotate": ("layout", "rotate"),
        "parabolic_intensity": ("layout", "parabolic_intensity"),
        "parabolic_apex": ("layout", "parabolic_apex"),
        "thick_color": ("p3", "thick_color"),
        "thin_color": ("p3", "thin_color"),
        "p3_sun_highlight": ("p3", "sun_highlight"),
        "sun_white_color": ("p3", "sun_white_color"),
        "sun_black_color": ("p3", "sun_black_color"),
        "p3_orientation_highlight": ("p3", "orientation_highlight"),
        "p3_vertex_highlight": ("p3", "vertex_highlight"),
        "p3_color_priority": ("p3", "color_priority"),
        "orientation_1_color": ("p3", "orientation_1_color"),
        "orientation_2_color": ("p3", "orientation_2_color"),
        "orientation_3_color": ("p3", "orientation_3_color"),
        "orientation_4_color": ("p3", "orientation_4_color"),
        "orientation_5_color": ("p3", "orientation_5_color"),
        "vertex_3_color": ("p3", "vertex_3_color"),
        "vertex_4_color": ("p3", "vertex_4_color"),
        "vertex_5_color": ("p3", "vertex_5_color"),
        "vertex_6_color": ("p3", "vertex_6_color"),
        "vertex_7_color": ("p3", "vertex_7_color"),
        "kite_color": ("p2", "kite_color"),
        "dart_color": ("p2", "dart_color"),
        "pentagon_a_color": ("p1", "pentagon_a_color"),
        "pentagon_b_color": ("p1", "pentagon_b_color"),
        "pentagon_c_color": ("p1", "pentagon_c_color"),
        "star_color": ("p1", "star_color"),
        "boat_color": ("p1", "boat_color"),
        "diamond_color": ("p1", "diamond_color"),
        "out_dir": ("output", "out_dir"),
        "prefix": ("output", "prefix"),
    }
    for key, value in vars(args).items():
        if key in path_map:
            _set_path(overrides, path_map[key], value)
    if args.no_borders:
        _set_path(overrides, ("layout", "borders"), [])
    elif hasattr(args, "border"):
        _set_path(
            overrides,
            ("layout", "borders"),
            [{"thickness": border.thickness, "color": border.color} for border in args.border],
        )
    if args.edge_profile is not None:
        _set_path(overrides, ("layout", "edge_profile"), args.edge_profile)
    elif args.p3_parabolic or args.p1_profiled is not None:
        _set_path(overrides, ("layout", "edge_profile"), "straight")
    return overrides


def _resolve_settings(args: argparse.Namespace) -> dict[str, Any]:
    preset_data = _load_preset_data(args.preset)
    merged = _deep_merge(preset_data, _build_cli_overrides(args))
    try:
        resolved = ParquetrySettings.model_validate(merged)
    except ValidationError as exc:
        source = args.preset.name if args.preset is not None else "settings"
        raise ValueError(f"Invalid preset values in {source}: {exc}") from exc
    return _flatten_settings(resolved)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Generate Penrose parquetry veneer SVGs using typed defaults and explicit TOML presets."
    )
    parser.add_argument(
        "--preset",
        type=Path,
        default=None,
        help="Path to a TOML preset (.cfg extension supported)",
    )
    parser.add_argument(
        "--tiling-family",
        choices=["P3", "P2", "P1"],
        default=argparse.SUPPRESS,
        help="Penrose tiling family (P3, P2, or P1)",
    )
    parser.add_argument(
        "--shape",
        choices=["circle", "oval", "rectangle"],
        default=argparse.SUPPRESS,
        help="Furniture shape kind (circle, oval, rectangle)",
    )
    parser.add_argument(
        "--width",
        type=float,
        default=argparse.SUPPRESS,
        help="Width (or diameter for circle) in selected units",
    )
    parser.add_argument(
        "--height",
        type=float,
        default=argparse.SUPPRESS,
        help="Height in selected units (defaults to width if omitted)",
    )
    parser.add_argument(
        "--units",
        choices=["mm", "in"],
        default=argparse.SUPPRESS,
        help="Measurement units (mm or in)",
    )
    parser.add_argument(
        "--border",
        action="append",
        type=parse_border,
        default=argparse.SUPPRESS,
        help="Border band as 'thickness:hex_color' (repeat up to 3 times, outer to inner)",
    )
    parser.add_argument(
        "--no-borders",
        action="store_true",
        default=False,
        help="Override config/defaults to use 0 border bands",
    )
    parser.add_argument(
        "--bleed",
        type=float,
        default=argparse.SUPPRESS,
        help="Overlap margin past inner border for hand trimming",
    )
    parser.add_argument(
        "--ngen",
        type=int,
        default=argparse.SUPPRESS,
        help="Requested decomposition generations, capped at the minimum tile edge",
    )
    parser.add_argument(
        "--min-edge",
        type=float,
        default=argparse.SUPPRESS,
        dest="min_tile_edge",
        help="Minimum tile edge length floor in selected units",
    )
    parser.add_argument(
        "--seed",
        choices=["star", "sun"],
        default=argparse.SUPPRESS,
        help="Centered seed motif (star or sun)",
    )
    parser.add_argument(
        "--rotate",
        type=float,
        default=argparse.SUPPRESS,
        help="Pattern rotation in degrees",
    )
    profiles = parser.add_mutually_exclusive_group()
    profiles.add_argument(
        "--p3-parabolic",
        action="store_true",
        help="Experiment with parabolic P3 tile edges (P3 only)",
    )
    profiles.add_argument(
        "--p1-profiled",
        nargs="?",
        choices=("parabolic", "spike", "puzzle"),
        const="spike",
        default=None,
        help="Experiment with P1 edge profiles (default: spike; P1 only)",
    )
    profiles.add_argument(
        "--edge-profile",
        choices=("straight", *PROFILE_KINDS),
        help="Edge profile for any tiling family (default: straight)",
    )
    parser.add_argument(
        "--parabolic-intensity",
        type=float,
        default=argparse.SUPPRESS,
        help="Signed parabolic edge depth as a percentage of the default (-225 to 225; 0 is straight)",
    )
    parser.add_argument(
        "--parabolic-apex",
        type=float,
        default=argparse.SUPPRESS,
        help="Parabolic apex position as a percentage of the edge (25-75)",
    )
    parser.add_argument(
        "--thick-color",
        default=argparse.SUPPRESS,
        help="Web-safe hex color for P3 thick rhombs",
    )
    parser.add_argument(
        "--thin-color",
        default=argparse.SUPPRESS,
        help="Web-safe hex color for P3 thin rhombs",
    )
    sun_highlight = parser.add_mutually_exclusive_group()
    sun_highlight.add_argument(
        "--p3-sun-highlight",
        action="store_true",
        default=argparse.SUPPRESS,
        help="Split P3 thick-rhomb suns into two selectable colors",
    )
    sun_highlight.add_argument(
        "--no-p3-sun-highlight",
        action="store_false",
        dest="p3_sun_highlight",
        default=argparse.SUPPRESS,
        help="Disable split P3 sun coloring",
    )
    parser.add_argument(
        "--sun-white-color",
        default=argparse.SUPPRESS,
        help="Web-safe hex color for one P3 sun class (white-vertex suns)",
    )
    parser.add_argument(
        "--sun-black-color",
        default=argparse.SUPPRESS,
        help="Web-safe hex color for one P3 sun class (black-vertex suns)",
    )
    for rule in ("orientation", "vertex"):
        highlight = parser.add_mutually_exclusive_group()
        highlight.add_argument(
            f"--p3-{rule}-highlight",
            action="store_true",
            default=argparse.SUPPRESS,
            dest=f"p3_{rule}_highlight",
            help=f"Enable P3 {rule} color rule",
        )
        highlight.add_argument(
            f"--no-p3-{rule}-highlight",
            action="store_false",
            default=argparse.SUPPRESS,
            dest=f"p3_{rule}_highlight",
            help=f"Disable P3 {rule} color rule",
        )
    parser.add_argument(
        "--p3-color-priority",
        default=argparse.SUPPRESS,
        help="Comma-separated P3 color rule order using sun,orientation,vertex",
    )
    for key in ("orientation_1", "orientation_2", "orientation_3", "orientation_4", "orientation_5", "vertex_3", "vertex_4", "vertex_5", "vertex_6", "vertex_7"):
        parser.add_argument(
            f"--{key.replace('_', '-')}-color",
            default=argparse.SUPPRESS,
            dest=f"{key}_color",
            help=f"Web-safe hex color for P3 {key.replace('_', ' ')}",
        )
    parser.add_argument(
        "--kite-color",
        default=argparse.SUPPRESS,
        help="Web-safe hex color for P2 kites",
    )
    parser.add_argument(
        "--dart-color",
        default=argparse.SUPPRESS,
        help="Web-safe hex color for P2 darts",
    )
    for key, label in (
        ("pentagon_a", "P1 pentagon A"),
        ("pentagon_b", "P1 pentagon B"),
        ("pentagon_c", "P1 pentagon C"),
        ("star", "P1 stars"),
        ("boat", "P1 boats"),
        ("diamond", "P1 diamonds"),
    ):
        parser.add_argument(
            f"--{key.replace('_', '-')}-color",
            default=argparse.SUPPRESS,
            dest=f"{key}_color",
            help=f"Web-safe hex color for {label}",
        )
    parser.add_argument(
        "--out-dir",
        type=Path,
        default=argparse.SUPPRESS,
        help="Output directory for generated SVG files",
    )
    parser.add_argument(
        "--prefix",
        default=argparse.SUPPRESS,
        help="Filename prefix with optional [parameter] macros (defaults to shape and width)",
    )
    return parser


def default_settings() -> dict[str, Any]:
    return _flatten_settings(ParquetryPreset())


def layout_spec_from_settings(merged: dict[str, Any]) -> LayoutSpec:
    priority = tuple(part.strip() for part in merged["p3_color_priority"].split(","))
    validate_color_priority(priority)
    profile = merged["edge_profile"]
    if profile not in ("straight", *PROFILE_KINDS):
        raise ValueError("Edge profile must be straight, parabolic, spike, puzzle, or spikes-and-arcs")
    intensity = float(merged["parabolic_intensity"])
    validate_parabolic_intensity(intensity)
    apex = float(merged["parabolic_apex"])
    validate_parabolic_apex(apex)
    units = merged["units"]
    width = float(merged["width"])
    height = float(merged["height"]) if merged["height"] is not None else width
    bleed = (
        float(merged["bleed"])
        if merged["bleed"] is not None
        else (10.0 if units == "mm" else 0.375)
    )
    borders = list(merged["borders"])
    return LayoutSpec(
        shape_kind=merged["shape"],
        width=width,
        height=height,
        borders=borders,
        units=units,
        bleed_margin=bleed,
        ngen=int(merged["ngen"]),
        min_tile_edge=float(merged["min_tile_edge"]) if merged["min_tile_edge"] is not None else None,
        seed_kind=merged["seed"],
        rotation_deg=float(merged["rotate"]),
        tiling_family=merged["tiling_family"],
        edge_profile=None if profile == "straight" else profile,
        parabolic_intensity=intensity,
        parabolic_apex=apex,
        tile_colors={
            "p3_thick": merged["thick_color"],
            "p3_thin": merged["thin_color"],
            "p3_thick_sun_white": merged["sun_white_color"],
            "p3_thick_sun_black": merged["sun_black_color"],
            **{key: merged[f"{key.removeprefix('p3_')}_color"] for key in P3_EXTRA_COLORS},
            "p2_kite": merged["kite_color"],
            "p2_dart": merged["dart_color"],
            "pentagon_a": merged["pentagon_a_color"],
            "pentagon_b": merged["pentagon_b_color"],
            "pentagon_c": merged["pentagon_c_color"],
            "star": merged["star_color"],
            "boat": merged["boat_color"],
            "diamond": merged["diamond_color"],
        },
        p3_sun_highlight=bool(merged["p3_sun_highlight"]),
        p3_orientation_highlight=bool(merged["p3_orientation_highlight"]),
        p3_vertex_highlight=bool(merged["p3_vertex_highlight"]),
        p3_color_priority=priority,
    )


def main() -> None:
    parser = build_parser()
    args = parser.parse_args()

    try:
        merged = _resolve_settings(args)
        spec = layout_spec_from_settings(merged)
        spec.p3_parabolic = args.p3_parabolic
        spec.p1_profiled = args.p1_profiled is not None
        spec.p1_profile_kind = args.p1_profiled or "spike"
        units = spec.units
        prefix = resolve_output_prefix(
            str(merged["prefix"]) if merged["prefix"] is not None else "[shape][width]",
            merged,
            spec,
        )
        result = build_layout(spec)
    except (ValueError, ValidationError, FileNotFoundError) as exc:
        parser.error(str(exc))

    out_dir = Path(merged["out_dir"])
    out_dir.mkdir(parents=True, exist_ok=True)

    borders_path = out_dir / f"{prefix}_borders.svg"
    tiles_path = out_dir / f"{prefix}_tiles_bleed.svg"
    preview_path = out_dir / f"{prefix}_combined_preview.svg"

    write_borders_svg(str(borders_path), spec, result)
    write_tiles_bleed_svg(str(tiles_path), spec, result)
    write_combined_preview_svg(str(preview_path), spec, result)

    print(f"Wrote SVGs to {out_dir.resolve()}:")
    print(f"  - {borders_path.name}")
    print(f"  - {tiles_path.name}")
    print(f"  - {preview_path.name}")
    print(
        f"Family: {spec.tiling_family}, "
        f"resolved edge: {result.effective_tile_edge:.3f}{units} "
        f"(minimum: {resolve_min_tile_edge(spec):.3f}{units}), "
        f"ngen: {result.effective_ngen} (requested: {spec.ngen})"
    )
    print(
        f"Tiles: {len(result.tiles)} total "
        f"(full interior: {result.interior_count}, overlap/trim zone: {result.overlap_count})"
    )


if __name__ == "__main__":
    main()
