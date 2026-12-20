import argparse
import configparser
import re
from pathlib import Path
from typing import Any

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


def _parse_opt_float(val: str | None) -> float | None:
    if val is None or val.strip() == "":
        return None
    return float(val.strip())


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


def load_cfg(cfg_path: Path | None) -> dict[str, Any]:
    """Load settings from a .cfg file into a flat dictionary."""
    settings: dict[str, Any] = {}
    if cfg_path is None:
        default_cfg = Path("parquetry.cfg")
        if not default_cfg.exists():
            return settings
        cfg_path = default_cfg
    elif not cfg_path.exists():
        raise FileNotFoundError(f"Config file not found: {cfg_path}")

    cp = configparser.ConfigParser()
    cp.read(cfg_path, encoding="utf-8")

    if cp.has_section("layout"):
        sec = cp["layout"]
        for removed in ("tile_edge", "scale_with_shape", "shape_edge_divisor"):
            if removed in sec and sec[removed].strip():
                raise ValueError(f"{removed} is no longer supported; use ngen and min_tile_edge")
        if "shape" in sec and sec["shape"].strip():
            settings["shape"] = sec["shape"].strip()
        if "width" in sec and sec["width"].strip():
            settings["width"] = float(sec["width"])
        if "height" in sec:
            settings["height"] = _parse_opt_float(sec["height"])
        if "units" in sec and sec["units"].strip():
            settings["units"] = sec["units"].strip()
        if "bleed" in sec and sec["bleed"].strip():
            settings["bleed"] = float(sec["bleed"])
        if "ngen" in sec and sec["ngen"].strip():
            settings["ngen"] = int(sec["ngen"])
        if "min_tile_edge" in sec:
            settings["min_tile_edge"] = _parse_opt_float(sec["min_tile_edge"])
        if "seed" in sec and sec["seed"].strip():
            settings["seed"] = sec["seed"].strip()
        if "rotate" in sec and sec["rotate"].strip():
            settings["rotate"] = float(sec["rotate"])
        if "tiling_family" in sec and sec["tiling_family"].strip():
            settings["tiling_family"] = sec["tiling_family"].strip().upper()
        if "edge_profile" in sec and sec["edge_profile"].strip():
            settings["edge_profile"] = sec["edge_profile"].strip().lower()
        if "parabolic_intensity" in sec and sec["parabolic_intensity"].strip():
            settings["parabolic_intensity"] = float(sec["parabolic_intensity"])
        if "parabolic_apex" in sec and sec["parabolic_apex"].strip():
            settings["parabolic_apex"] = float(sec["parabolic_apex"])

    if cp.has_section("borders"):
        sec = cp["borders"]
        cfg_borders: list[BorderBand] = []
        for key in ("border_1", "border_2", "border_3"):
            if key in sec and sec[key].strip():
                cfg_borders.append(parse_border(sec[key].strip()))
        settings["borders"] = cfg_borders

    if cp.has_section("p3"):
        sec = cp["p3"]
        if "sun_highlight" in sec and sec["sun_highlight"].strip():
            settings["p3_sun_highlight"] = sec.getboolean("sun_highlight")
        if "thick_color" in sec and sec["thick_color"].strip():
            settings["thick_color"] = sec["thick_color"].strip()
        if "thin_color" in sec and sec["thin_color"].strip():
            settings["thin_color"] = sec["thin_color"].strip()
        if "sun_white_color" in sec and sec["sun_white_color"].strip():
            settings["sun_white_color"] = sec["sun_white_color"].strip()
        if "sun_black_color" in sec and sec["sun_black_color"].strip():
            settings["sun_black_color"] = sec["sun_black_color"].strip()
        for rule in ("orientation", "vertex"):
            key = f"{rule}_highlight"
            if key in sec and sec[key].strip():
                settings[f"p3_{key}"] = sec.getboolean(key)
        if "color_priority" in sec:
            settings["p3_color_priority"] = sec["color_priority"].strip()
        for tile_key in P3_EXTRA_COLORS:
            key = f"{tile_key.removeprefix('p3_')}_color"
            if key in sec and sec[key].strip():
                settings[key] = sec[key].strip()

    if cp.has_section("p2"):
        sec = cp["p2"]
        if "kite_color" in sec and sec["kite_color"].strip():
            settings["kite_color"] = sec["kite_color"].strip()
        if "dart_color" in sec and sec["dart_color"].strip():
            settings["dart_color"] = sec["dart_color"].strip()

    if cp.has_section("p1"):
        sec = cp["p1"]
        if "segment_length" in sec and sec["segment_length"].strip():
            raise ValueError("P1 segment_length is no longer supported; use ngen and min_tile_edge")
        for key in (
            "pentagon_a_color",
            "pentagon_b_color",
            "pentagon_c_color",
            "star_color",
            "boat_color",
            "diamond_color",
        ):
            if key in sec and sec[key].strip():
                settings[key] = sec[key].strip()

    if cp.has_section("output"):
        sec = cp["output"]
        if "out_dir" in sec and sec["out_dir"].strip():
            settings["out_dir"] = Path(sec["out_dir"].strip())
        if "prefix" in sec and sec["prefix"].strip():
            settings["prefix"] = sec["prefix"].strip()

    return settings


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Generate Penrose parquetry veneer SVGs using .cfg defaults and CLI overrides."
    )
    parser.add_argument(
        "--config",
        type=Path,
        default=None,
        help="Path to .cfg file (defaults to ./parquetry.cfg if present)",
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
        "--parabolic-intensity", type=float, default=argparse.SUPPRESS,
        help="Signed parabolic edge depth as a percentage of the default (-225 to 225; 0 is straight)",
    )
    parser.add_argument(
        "--parabolic-apex", type=float, default=argparse.SUPPRESS,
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
    return {
        "tiling_family": "P3",
        "edge_profile": "straight",
        "parabolic_intensity": 100.0,
        "parabolic_apex": 30.0,
        "shape": "rectangle",
        "width": 406.4,
        "height": None,
        "units": "mm",
        "borders": None,
        "bleed": None,
        "ngen": 5,
        "min_tile_edge": None,
        "seed": "star",
        "rotate": 0.0,
        # P3 colors
        "p3_sun_highlight": False,
        "p3_orientation_highlight": False,
        "p3_vertex_highlight": False,
        "p3_color_priority": ",".join(P3_COLOR_RULES),
        "thick_color": "#003366",
        "thin_color": "#FFFF00",
        "sun_white_color": "#FFCC00",
        "sun_black_color": "#CC3333",
        **{f"{key.removeprefix('p3_')}_color": color for key, color in P3_EXTRA_COLORS.items()},
        # P2 colors
        "kite_color": "#003366",
        "dart_color": "#FFCC00",
        # P1 colors
        "pentagon_a_color": "#003366",
        "pentagon_b_color": "#336699",
        "pentagon_c_color": "#6699CC",
        "star_color": "#CC3333",
        "boat_color": "#FFCC00",
        "diamond_color": "#FF9900",
        # Output
        "out_dir": Path("images"),
        "prefix": None,
    }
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

    if merged["borders"] is not None:
        borders = list(merged["borders"])
    else:
        borders = [BorderBand(25.4 if units == "mm" else 1.0, "#003300")]

    return LayoutSpec(
        shape_kind=merged["shape"],
        width=width,
        height=height,
        borders=borders,
        units=units,
        bleed_margin=bleed,
        ngen=int(merged["ngen"]),
        min_tile_edge=_parse_opt_float(str(merged["min_tile_edge"])) if merged["min_tile_edge"] is not None else None,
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
        cfg = load_cfg(getattr(args, "config", None))
    except ValueError as exc:
        parser.error(str(exc))

    merged = default_settings()
    merged.update(cfg)
    for key, val in vars(args).items():
        if key not in ("config", "no_borders", "p3_parabolic", "p1_profiled", "edge_profile"):
            merged["borders" if key == "border" else key] = val
    if args.no_borders:
        merged["borders"] = []
    if args.edge_profile is not None:
        merged["edge_profile"] = args.edge_profile
    elif args.p3_parabolic or args.p1_profiled is not None:
        merged["edge_profile"] = "straight"
    out_dir = Path(merged["out_dir"])
    try:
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
    except ValueError as exc:
        parser.error(str(exc))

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