import argparse
from pathlib import Path

from parquetry import (
    BorderBand,
    LayoutSpec,
    build_layout,
    write_border_and_cnc_svg,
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


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Generate Penrose parquetry veneer SVGs (borders/CNC, bleed tiles, and overlay preview)."
    )
    parser.add_argument(
        "--shape",
        choices=["circle", "oval", "rectangle"],
        default="rectangle",
        help="Furniture shape kind (default: rectangle)",
    )
    parser.add_argument(
        "--width",
        type=float,
        default=406.4,
        help="Width (or diameter for circle) in selected units (default: 406.4)",
    )
    parser.add_argument(
        "--height",
        type=float,
        default=None,
        help="Height in selected units; defaults to --width if omitted",
    )
    parser.add_argument(
        "--units",
        choices=["mm", "in"],
        default="mm",
        help="Measurement units (default: mm)",
    )
    parser.add_argument(
        "--border",
        action="append",
        type=parse_border,
        default=None,
        help="Border band as 'thickness:hex_color' (repeat up to 3 times, outer to inner). "
             "Pass --no-borders for zero borders.",
    )
    parser.add_argument(
        "--no-borders",
        action="store_true",
        help="Generate pattern with no border bands",
    )
    parser.add_argument(
        "--bleed",
        type=float,
        default=None,
        help="Overlap margin past inner border for hand trimming (default: 10.0 mm or 0.375 in)",
    )
    parser.add_argument(
        "--ngen",
        type=int,
        default=5,
        help="Deflation generations (default: 5)",
    )
    parser.add_argument(
        "--tile-edge",
        type=float,
        default=None,
        help="Target tile edge length in selected units (default: 14.0 mm or 0.55 in)",
    )
    parser.add_argument(
        "--rotate",
        type=float,
        default=0.0,
        help="Pattern rotation in degrees (default: 0.0)",
    )
    parser.add_argument(
        "--thick-color",
        default="#003366",
        help="Web-safe hex color for thick rhombs (default: #003366)",
    )
    parser.add_argument(
        "--thin-color",
        default="#FFFF00",
        help="Web-safe hex color for thin rhombs (default: #FFFF00)",
    )
    parser.add_argument(
        "--out-dir",
        type=Path,
        default=Path("images"),
        help="Output directory for generated SVG files (default: images)",
    )
    parser.add_argument(
        "--prefix",
        default="layout",
        help="Filename prefix for generated SVGs (default: layout)",
    )
    return parser


def main() -> None:
    args = build_parser().parse_args()

    height = args.width if args.height is None else args.height
    bleed = args.bleed if args.bleed is not None else (10.0 if args.units == "mm" else 0.375)
    tile_edge = args.tile_edge if args.tile_edge is not None else (14.0 if args.units == "mm" else 0.55)

    if args.no_borders:
        borders = []
    elif args.border is not None:
        borders = args.border
    else:
        default_thick = 25.4 if args.units == "mm" else 1.0
        borders = [BorderBand(default_thick, "#003300")]

    spec = LayoutSpec(
        shape_kind=args.shape,
        width=args.width,
        height=height,
        borders=borders,
        units=args.units,
        bleed_margin=bleed,
        ngen=args.ngen,
        tile_edge=tile_edge,
        rotation_deg=args.rotate,
        tile_colors={
            "p3_thick": args.thick_color,
            "p3_thin": args.thin_color,
        },
    )

    result = build_layout(spec)

    args.out_dir.mkdir(parents=True, exist_ok=True)
    borders_path = args.out_dir / f"{args.prefix}_borders_and_cnc.svg"
    tiles_path = args.out_dir / f"{args.prefix}_tiles_bleed.svg"
    preview_path = args.out_dir / f"{args.prefix}_combined_preview.svg"

    write_border_and_cnc_svg(str(borders_path), spec, result)
    write_tiles_bleed_svg(str(tiles_path), spec, result)
    write_combined_preview_svg(str(preview_path), spec, result)

    print(f"Wrote SVGs to {args.out_dir.resolve()}:")
    print(f"  - {borders_path.name}")
    print(f"  - {tiles_path.name}")
    print(f"  - {preview_path.name}")
    print(
        f"Tiles: {len(result.tiles)} total "
        f"(full interior: {result.interior_count}, overlap/trim zone: {result.overlap_count})"
    )


if __name__ == "__main__":
    main()