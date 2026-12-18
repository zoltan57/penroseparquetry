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
        shape_kind="circle",
        width=355.6,
        height=355.6,
        units="mm",
        bleed_margin=8.0,
        borders=[BorderBand(6.35, "#003300")],
        ngen=5,
        tile_edge=14.0,
        tile_colors={"p3_thick": "#003366", "p3_thin": "#FFFF00"},
    )
    res = build_layout(spec)
    write_border_and_cnc_svg("out_borders_and_cnc.svg", spec, res)
    write_tiles_bleed_svg("out_tiles_bleed.svg", spec, res)
    write_combined_preview_svg("out_combined_preview.svg", spec, res)
    print(f"Total tiles: {len(res.tiles)} (interior: {res.interior_count}, overlap: {res.overlap_count})")