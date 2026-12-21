import argparse
from pathlib import Path
from typing import Any

from .config import (
    default_settings,
    layout_spec_from_settings,
    resolve_output_prefix,
    resolve_settings,
)
from .edge_profiles import PROFILE_KINDS
from .layout import (
    BorderBand,
    build_layout,
    resolve_min_tile_edge,
    write_borders_svg,
    write_combined_preview_svg,
    write_tiles_bleed_svg,
)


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


def _set_path(target: dict[str, Any], path: tuple[str, ...], value: Any) -> None:
    current = target
    for key in path[:-1]:
        existing = current.get(key)
        if not isinstance(existing, dict):
            existing = {}
            current[key] = existing
        current = existing
    current[path[-1]] = value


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
        help="Override preset/defaults to use 0 border bands",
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
        help="Filename prefix with optional [parameter] macros (defaults to the configured template)",
    )
    return parser


def main() -> None:
    parser = build_parser()
    args = parser.parse_args()

    try:
        merged = resolve_settings(args.preset, _build_cli_overrides(args))
        spec = layout_spec_from_settings(merged)
        spec.p3_parabolic = args.p3_parabolic
        spec.p1_profiled = args.p1_profiled is not None
        spec.p1_profile_kind = args.p1_profiled or "spike"
        units = spec.units
        prefix = resolve_output_prefix(
            str(merged["prefix"]) if merged["prefix"] is not None else default_settings()["prefix"],
            merged,
            spec,
        )
        result = build_layout(spec)
    except (ValueError, FileNotFoundError) as exc:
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
