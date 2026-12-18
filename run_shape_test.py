from penroseparquetry.layout import (
    BorderBand,
    LayoutSpec,
    build_layout,
    write_border_and_cnc_svg,
    write_combined_preview_svg,
    write_tiles_bleed_svg,
)

if __name__ == "__main__":
    spec = LayoutSpec(
        shape_kind="rectangle",
        width=406.4,          # 16 in
        height=406.4,         # 16 in
        units="mm",
        bleed_margin=10.0,    # ~0.39 in overlap past inner border for knife trimming
        borders=[BorderBand(25.4, "#003300")],  # 1 in border
        ngen=5,
        tile_edge=14.0,
        tile_colors={"p3_thick": "#003366", "p3_thin": "#FFFF00"},
    )
    res = build_layout(spec)
    write_border_and_cnc_svg("sq16_borders_and_cnc.svg", spec, res)
    write_tiles_bleed_svg("sq16_tiles_bleed.svg", spec, res)
    write_combined_preview_svg("sq16_combined_preview.svg", spec, res)
    print(
        f"Total tiles: {len(res.tiles)} "
        f"(full interior: {res.interior_count}, overlap/trim zone: {res.overlap_count})"
    )