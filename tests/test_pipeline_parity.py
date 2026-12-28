from xml.etree import ElementTree

import pytest
from shapely.geometry import Point
from shapely.ops import unary_union

from penroseparquetry import (
    build_layout,
    create_layout_spec,
    render_borders_svg,
    render_combined_preview_svg,
    render_tiles_bleed_svg,
)


SVG = "{http://www.w3.org/2000/svg}"


def _build_family_layout(family: str):
    spec = create_layout_spec(
        {
            "layout": {
                "tiling_family": family,
                "shape": "rectangle",
                "width": 120,
                "height": 100,
                "bleed": 10,
                "ngen": 4,
                "min_tile_edge": 25,
            }
        }
    )
    return spec, build_layout(spec)


@pytest.mark.parametrize("family", ["P1", "P2", "P3"])
def test_family_pipeline_produces_non_empty_polygons_covering_bleed(family: str):
    spec, result = _build_family_layout(family)
    assert result.tiles
    coverage = unary_union([tile.poly for tile in result.tiles])
    assert coverage.covers(Point(0, 0))
    assert result.bleed_zone.difference(coverage).area < spec.min_tile_edge**2 * 1e-4


@pytest.mark.parametrize("family", ["P1", "P2", "P3"])
def test_family_pipeline_exports_consistent_layer_keys(family: str):
    spec, result = _build_family_layout(family)
    borders = ElementTree.fromstring(render_borders_svg(spec, result))
    tiles = ElementTree.fromstring(render_tiles_bleed_svg(spec, result))
    combined = ElementTree.fromstring(render_combined_preview_svg(spec, result))

    border_ids = {node.get("id") for node in borders.iter(f"{SVG}g")}
    tile_ids = {node.get("id") for node in tiles.iter(f"{SVG}g")}
    combined_ids = {node.get("id") for node in combined.iter(f"{SVG}g")}

    assert {"cnc_outline", "borders", "inner_trim_reference"}.issubset(border_ids)
    assert {"veneer_tiles", "hand_trim_guide"}.issubset(tile_ids)
    assert {"veneer_tiles", "borders_overlay", "cnc_outline"}.issubset(combined_ids)
