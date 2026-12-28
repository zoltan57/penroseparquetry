import math

from penroseparquetry import build_layout, create_layout_spec
from penroseparquetry.p1_tiling import generate_p1
from penroseparquetry.p2_tiling import generate_p2
from penroseparquetry.p3_tiling import generate_p3


def test_ngen_zero_returns_valid_seed_coverage():
    for family in ("P1", "P2", "P3"):
        spec = create_layout_spec(
            {"layout": {"tiling_family": family, "shape": "rectangle", "width": 120, "height": 100, "ngen": 0}}
        )
        result = build_layout(spec)
        assert result.effective_ngen == 0
        assert result.tiles


def test_min_edge_floor_stops_refinement_early():
    for family in ("P1", "P2", "P3"):
        spec = create_layout_spec(
            {
                "layout": {
                    "tiling_family": family,
                    "shape": "rectangle",
                    "width": 914,
                    "height": 610,
                    "min_tile_edge": 25,
                    "ngen": 20,
                }
            }
        )
        result = build_layout(spec)
        assert result.effective_tile_edge == 25
        assert result.effective_ngen < 20


def test_generation_cap_is_bounded_by_requested_ngen():
    cases = (
        (generate_p1, {"profiled": False, "profile_kind": "spike", "parabolic_intensity": 100, "parabolic_apex": 40}),
        (generate_p2, {"profile_kind": None, "parabolic_intensity": 100, "parabolic_apex": 40}),
        (
            generate_p3,
            {
                "parabolic": False,
                "profile_kind": None,
                "parabolic_intensity": 100,
                "parabolic_apex": 40,
                "sun_coloring": False,
                "orientation_coloring": False,
                "vertex_coloring": False,
                "color_priority": ("sun", "orientation", "vertex"),
            },
        ),
    )
    for generator, kwargs in cases:
        _, _, generations = generator(0, 30, ngen=2, seed_kind="star", rotation_deg=0, **kwargs)
        assert generations == 2


def test_generated_polygons_have_finite_non_zero_edges():
    for family in ("P1", "P2", "P3"):
        spec = create_layout_spec(
            {"layout": {"tiling_family": family, "shape": "rectangle", "width": 120, "height": 100, "ngen": 3}}
        )
        result = build_layout(spec)
        assert result.tiles
        for tile in result.tiles:
            coords = list(tile.poly.exterior.coords)
            for x, y in coords:
                assert math.isfinite(x)
                assert math.isfinite(y)
            for first, second in zip(coords, coords[1:]):
                length = math.hypot(first[0] - second[0], first[1] - second[1])
                assert length > 0
