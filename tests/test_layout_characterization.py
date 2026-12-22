"""Characterize current output, not the mathematical correctness of the tilings."""

import tempfile
import unittest
from pathlib import Path
from typing import Literal
from unittest.mock import patch
from xml.etree import ElementTree

from shapely.affinity import rotate
from shapely.geometry import Point
from shapely.ops import unary_union

from geometry_helpers import generate_p1, generate_p2, generate_p3, layout_spec as LayoutSpec
from penroseparquetry import render_borders_svg, write_borders_svg
from penroseparquetry.layout import (
    BorderBand,
    LayoutResult,
    build_layout,
    make_outer_shape,
    poly_to_svg_d,
    render_combined_preview_svg,
    render_tiles_bleed_svg,
    write_combined_preview_svg,
    write_tiles_bleed_svg,
)


class LayoutCharacterizationTests(unittest.TestCase):
    def layout(self, family: Literal["P1", "P2", "P3"]) -> LayoutResult:
        return build_layout(
            LayoutSpec(
                shape_kind="rectangle",
                width=120,
                height=100,
                units="mm",
                borders=[BorderBand(5, "#003300")],
                bleed_margin=10,
                min_tile_edge=25,
                ngen=4,
                tiling_family=family,
            )
        )

    def test_positive_parabolic_intensities_cover_all_families(self):
        for family in ("P1", "P2", "P3"):
            for seed in ("sun", "star"):
                previews = []
                for intensity in (50, 150):
                    with self.subTest(family=family, seed=seed, intensity=intensity):
                        spec = LayoutSpec(
                            shape_kind="rectangle", width=90, height=80, borders=[],
                            min_tile_edge=25, ngen=3, tiling_family=family, seed_kind=seed,
                            edge_profile="parabolic", parabolic_intensity=intensity,
                        )
                        result = build_layout(spec)
                        coverage = unary_union([tile.poly for tile in result.tiles])
                        self.assertLess(result.bleed_zone.difference(coverage).area, 1e-5)
                        previews.append(render_tiles_bleed_svg(spec, result))
                self.assertNotEqual(*previews)

    def test_signed_parabolas_cover_all_families(self):
        for family in ("P1", "P2", "P3"):
            for seed in ("sun", "star"):
                for intensity, apex in ((0, 25), (0, 75), (-1, 25), (1, 75), (-25, 50), (25, 50)):
                    with self.subTest(family=family, seed=seed, intensity=intensity, apex=apex):
                        spec = LayoutSpec(
                            shape_kind="rectangle", width=90, height=80, borders=[],
                            min_tile_edge=25, ngen=3, tiling_family=family, seed_kind=seed,
                            edge_profile="parabolic", parabolic_intensity=intensity, parabolic_apex=apex,
                        )
                        result = build_layout(spec)
                        polygons = [tile.poly for tile in result.tiles]
                        coverage = unary_union(polygons)
                        self.assertTrue(all(poly.is_valid for poly in polygons))
                        self.assertLess(result.bleed_zone.difference(coverage).area, 1e-5)
                        self.assertLess(sum(poly.area for poly in polygons) - coverage.area, 1e-5)

    def test_extreme_parabolic_combination_is_rejected(self):
        spec = LayoutSpec(
            shape_kind="rectangle", width=90, height=80, borders=[],
            min_tile_edge=25, ngen=3, tiling_family="P3", seed_kind="star",
            edge_profile="parabolic", parabolic_intensity=225, parabolic_apex=50,
        )
        with self.assertRaisesRegex(ValueError, "adjust the apex or move intensity toward 0%"):
            build_layout(spec)

    def test_p1_layout_covers_the_bleed_zone(self):
        result = self.layout("P1")

        self.assertEqual(result.field.bounds, (-55.0, -45.0, 55.0, 45.0))
        self.assertEqual(result.bleed_zone.bounds, (-65.0, -55.0, 65.0, 55.0))
        self.assertEqual(result.effective_tile_edge, 25)
        self.assertGreater(result.effective_ngen, 0)
        polys = [tile.poly for tile in result.tiles]
        coverage = unary_union(polys)
        self.assertLess(result.bleed_zone.difference(coverage).area, 1e-6)
        self.assertLess(sum(poly.area for poly in polys) - coverage.area, 1e-6)
        self.assertTrue(all(poly.is_valid for poly in polys))
        expected_colors = {
            "p1_pentagon_a": "#003366",
            "p1_pentagon_b": "#336699",
            "p1_pentagon_c": "#6699CC",
            "p1_star": "#CC3333",
            "p1_boat": "#FFCC00",
            "p1_diamond": "#FF9900",
        }
        self.assertEqual(
            {tile.tile_type: tile.color for tile in result.tiles},
            {kind: expected_colors[kind] for kind in {tile.tile_type for tile in result.tiles}},
        )

    def test_p1_large_circle_reaches_minimum_without_unneeded_generation(self):
        result = build_layout(LayoutSpec(
            shape_kind="circle", width=914, height=610,
            borders=[BorderBand(25, "#003300"), BorderBand(6, "#FFFFFF")],
            bleed_margin=12.5, min_tile_edge=25, ngen=5, tiling_family="P1",
        ))

        self.assertEqual(result.effective_ngen, 4)
        self.assertEqual(result.effective_tile_edge, 25)
        polygons = [tile.poly for tile in result.tiles]
        coverage = unary_union(polygons)
        self.assertLess(result.bleed_zone.difference(coverage).area, 1e-4)
        self.assertLess(sum(poly.area for poly in polygons) - coverage.area, 1e-4)

    def test_p3_layout_characterization(self):
        result = self.layout("P3")

        self.assertEqual(result.field.bounds, (-55.0, -45.0, 55.0, 45.0))
        self.assertEqual(result.effective_tile_edge, 25)
        self.assertGreater(result.effective_ngen, 0)
        self.assertLessEqual(result.effective_ngen, 4)
        self.assertGreater(result.interior_count, 0)
        self.assertGreater(result.overlap_count, 0)
        self.assertEqual({tile.tile_type for tile in result.tiles}, {"p3_thick", "p3_thin"})
        colors = {tile.tile_type: tile.color for tile in result.tiles}
        self.assertEqual(colors, {"p3_thick": "#003366", "p3_thin": "#FFFF00"})
        self.assertTrue(all(tile.poly.is_valid and not tile.poly.is_empty for tile in result.tiles))
        coverage = unary_union([tile.poly for tile in result.tiles])
        self.assertLess(result.bleed_zone.difference(coverage).area, 1e-5)

    def test_p1_rotated_sun_layout_covers_bleed(self):
        result = build_layout(
            LayoutSpec(
                shape_kind="rectangle",
                width=100,
                height=100,
                units="mm",
                borders=[],
                bleed_margin=10,
                min_tile_edge=25,
                tiling_family="P1",
                seed_kind="sun",
                rotation_deg=36,
            )
        )

        polys = [tile.poly for tile in result.tiles]
        coverage = unary_union(polys)
        self.assertLess(result.bleed_zone.difference(coverage).area, 1e-6)
        self.assertLess(sum(poly.area for poly in polys) - coverage.area, 1e-6)

    def test_p3_rotated_sun_layout_characterization(self):
        result = build_layout(
            LayoutSpec(
                shape_kind="rectangle",
                width=100,
                height=100,
                units="mm",
                borders=[],
                bleed_margin=10,
                min_tile_edge=25,
                ngen=4,
                tiling_family="P3",
                seed_kind="sun",
                rotation_deg=36,
            )
        )

        self.assertGreater(result.interior_count, 0)
        self.assertGreater(result.overlap_count, 0)
        coverage = unary_union([tile.poly for tile in result.tiles])
        self.assertLess(result.bleed_zone.difference(coverage).area, 1e-5)

    def test_p3_sun_highlight_uses_optional_color_keys(self):
        result = build_layout(
            LayoutSpec(
                shape_kind="rectangle",
                width=160,
                height=140,
                units="mm",
                borders=[],
                bleed_margin=10,
                min_tile_edge=25,
                ngen=4,
                tiling_family="P3",
                seed_kind="star",
                p3_sun_highlight=True,
                tile_colors={
                    "p3_thick": "#003366",
                    "p3_thin": "#FFFF00",
                    "p3_thick_sun_white": "#FFCC00",
                    "p3_thick_sun_black": "#CC3333",
                },
            )
        )
        counts = {tile.tile_type: 0 for tile in result.tiles}
        colors: dict[str, str] = {}
        for tile in result.tiles:
            counts[tile.tile_type] = counts.get(tile.tile_type, 0) + 1
            colors[tile.tile_type] = tile.color
        self.assertGreater(counts.get("p3_thick_sun_white", 0), 0)
        self.assertGreater(counts.get("p3_thick_sun_black", 0), 0)
        self.assertEqual(colors["p3_thick_sun_white"], "#FFCC00")
        self.assertEqual(colors["p3_thick_sun_black"], "#CC3333")

    def test_p1_generator_supports_rotation(self):
        unrotated, edge, count = generate_p1(25, 30, ngen=4, seed_kind="sun")
        rotated, rotated_edge, rotated_count = generate_p1(
            25, 30, ngen=4, seed_kind="sun", rotation_deg=36
        )

        self.assertEqual((edge, count), (rotated_edge, rotated_count))
        self.assertEqual([kind for kind, _ in unrotated], [kind for kind, _ in rotated])
        for (_, original), (_, actual) in zip(unrotated, rotated):
            expected = rotate(original, 36, origin=(0, 0))
            self.assertLess(actual.symmetric_difference(expected).area, 25**2 * 1e-7)

    def test_p1_generator_covers_target_radius_for_both_seeds(self):
        target = Point(0, 0).buffer(80, quad_segs=64)
        for seed in ("star", "sun"):
            with self.subTest(seed=seed):
                tiles, edge, generations = generate_p1(25, 80, ngen=4, seed_kind=seed)
                polys = [poly for _, poly in tiles]
                coverage = unary_union(polys)
                self.assertEqual(edge, 25)
                self.assertGreater(generations, 0)
                self.assertLess(target.difference(coverage).area, 1e-6)
                self.assertLess(sum(poly.area for poly in polys) - coverage.area, 1e-6)
                for poly in polys:
                    vertices = list(poly.exterior.coords)
                    for first, second in zip(vertices, vertices[1:]):
                        self.assertAlmostEqual(
                            ((first[0] - second[0]) ** 2 + (first[1] - second[1]) ** 2) ** 0.5,
                            edge,
                            places=6,
                        )

    def test_p1_small_target_keeps_centered_seed(self):
        for seed in ("star", "sun"):
            with self.subTest(seed=seed):
                tiles, _, generations = generate_p1(25, 1, ngen=4, seed_kind=seed)
                self.assertEqual(generations, 0)
                self.assertEqual(len(tiles), 1)
                self.assertLess(tiles[0][1].centroid.distance(Point(0, 0)), 1e-7)

    def test_generation_controls_density_until_minimum_edge(self):
        for family in ("P1", "P2", "P3"):
            with self.subTest(family=family):
                def result(ngen):
                    return build_layout(LayoutSpec(
                        shape_kind="rectangle", width=120, height=100,
                        borders=[], bleed_margin=0, min_tile_edge=10,
                        ngen=ngen, tiling_family=family,
                    ))

                coarse, medium, fine, capped = (result(n) for n in (0, 1, 2, 20))
                self.assertGreater(coarse.effective_tile_edge, medium.effective_tile_edge)
                self.assertGreater(medium.effective_tile_edge, fine.effective_tile_edge)
                self.assertGreater(len(fine.tiles), len(coarse.tiles))
                self.assertEqual(capped.effective_tile_edge, 10)
                self.assertLess(capped.effective_ngen, 20)
                capped_again = result(capped.effective_ngen + 2)
                self.assertEqual(capped.effective_ngen, capped_again.effective_ngen)
                self.assertEqual(capped.effective_tile_edge, capped_again.effective_tile_edge)
                for layout in (coarse, medium, fine, capped):
                    coverage = unary_union([tile.poly for tile in layout.tiles])
                    self.assertLess(layout.field.difference(coverage).area, 1e-5)

    def test_generator_contract_for_both_seeds(self):
        cases = (
            (generate_p1, "star", 2, 86),
            (generate_p1, "sun", 3, 271),
            (generate_p2, "star", 3, 85),
            (generate_p2, "sun", 2, 45),
            (generate_p3, "star", 2, 60),
            (generate_p3, "sun", 2, 65),
        )
        for generate, seed, expected_count, expected_tiles in cases:
            with self.subTest(family=generate.__name__, seed=seed):
                coarse, coarse_edge, coarse_count = generate(25, 70, 0, seed, 23)
                tiles, edge, count = generate(25, 70, 8, seed, 23)
                self.assertEqual(coarse_count, 0)
                self.assertGreater(coarse_edge, 25)
                self.assertEqual((edge, count, len(tiles)), (25, expected_count, expected_tiles))
                for patch in (coarse, tiles):
                    polygons = [polygon for _, polygon in patch]
                    coverage = unary_union(polygons)
                    self.assertLess(Point(0, 0).buffer(70).difference(coverage).area, 1e-5)
                    self.assertLess(sum(poly.area for poly in polygons) - coverage.area, 1e-5)

    def test_oval_is_centered_and_has_requested_dimensions(self):
        oval = make_outer_shape(LayoutSpec(shape_kind="oval", width=100, height=60, min_tile_edge=25))
        self.assertEqual(oval.bounds, (-50.0, -30.0, 50.0, 30.0))

    def test_p3_reports_tile_limit_before_reaching_minimum(self):
        with patch("penroseparquetry.p3_tiling._MAX_TILES", 10), self.assertRaisesRegex(
            ValueError, "P3 requested generations require more than"
        ):
            build_layout(LayoutSpec(
                shape_kind="rectangle", width=1000, height=1000, borders=[],
                min_tile_edge=1, ngen=10, tiling_family="P3",
            ))

    def test_p1_rejects_invalid_generator_options(self):
        for kwargs in (
            {"target_radius": float("nan")},
            {"target_radius": -1},
            {"target_radius": 30, "seed_kind": "invalid"},
            {"target_radius": 30, "rotation_deg": float("inf")},
            {"target_radius": 30, "ngen": -1},
        ):
            with self.subTest(kwargs=kwargs), self.assertRaises(ValueError):
                generate_p1(25, **{"ngen": 2, **kwargs})
        tiles, edge, count = generate_p1(0, 30, ngen=2)
        self.assertEqual(count, 2)
        self.assertGreater(edge, 0)
        self.assertLess(Point(0, 0).buffer(30).difference(unary_union([p for _, p in tiles])).area, 1e-5)

    def test_p1_reports_tile_limit_before_refining(self):
        with patch("penroseparquetry.p1_tiling._MAX_TILES", 1), self.assertRaisesRegex(
            ValueError, "P1 requested generations require more than"
        ):
            generate_p1(25, 70, ngen=2)

    def test_p2_layout_covers_bleed_with_configured_colors(self):
        result = self.layout("P2")
        coverage = unary_union([tile.poly for tile in result.tiles])
        self.assertLess(result.bleed_zone.difference(coverage).area, 1e-5)
        self.assertEqual(
            {tile.tile_type: tile.color for tile in result.tiles},
            {"p2_kite": "#003366", "p2_dart": "#FFCC00"},
        )

    def test_svg_renderers_match_file_exports(self):
        spec = LayoutSpec(
            shape_kind="rectangle",
            width=120,
            height=100,
            units="mm",
            borders=[BorderBand(5, "#003300")],
            bleed_margin=10,
            min_tile_edge=25,
            ngen=4,
            tiling_family="P3",
        )
        result = build_layout(spec)
        renderers_and_writers = (
            ("borders", render_borders_svg, write_borders_svg),
            ("tiles", render_tiles_bleed_svg, write_tiles_bleed_svg),
            ("preview", render_combined_preview_svg, write_combined_preview_svg),
        )
        with tempfile.TemporaryDirectory() as temporary_directory:
            for name, renderer, writer in renderers_and_writers:
                with self.subTest(svg=name):
                    rendered = renderer(spec, result)
                    ElementTree.fromstring(rendered)
                    output_path = Path(temporary_directory) / f"{name}.svg"
                    writer(str(output_path), spec, result)
                    with output_path.open(encoding="utf-8") as file:
                        self.assertEqual(file.read(), rendered)

    def test_tiles_viewport_contains_every_selected_tile(self):
        for family in ("P1", "P2", "P3"):
            for profile in (None, "spike"):
                with self.subTest(family=family, profile=profile):
                    spec = LayoutSpec(
                        shape_kind="rectangle", width=120, height=100, borders=[],
                        bleed_margin=10, min_tile_edge=25, ngen=2,
                        tiling_family=family, edge_profile=profile,
                    )
                    result = build_layout(spec)
                    root = ElementTree.fromstring(render_tiles_bleed_svg(spec, result))
                    x, y, width, height = map(float, root.get("viewBox").split())
                    for tile in result.tiles:
                        minx, miny, maxx, maxy = tile.poly.bounds
                        self.assertGreaterEqual(minx, x - 1e-5)
                        self.assertLessEqual(maxx, x + width + 1e-5)
                        self.assertGreaterEqual(-maxy, y - 1e-5)
                        self.assertLessEqual(-miny, y + height + 1e-5)

    def test_nonfinite_dimensions_and_border_are_rejected(self):
        for value in (float("nan"), float("inf"), float("-inf")):
            for field in ("width", "height"):
                with self.subTest(field=field, value=value):
                    spec = LayoutSpec(shape_kind="rectangle", width=100, height=80, min_tile_edge=25)
                    setattr(spec, field, value)
                    with self.assertRaisesRegex(ValueError, "finite and positive"):
                        build_layout(spec)
            with self.subTest(field="border", value=value):
                spec = LayoutSpec(
                    shape_kind="rectangle", width=100, height=80, min_tile_edge=25,
                    borders=[BorderBand(value, "#003300")],
                )
                with self.assertRaisesRegex(ValueError, "finite and non-negative"):
                    build_layout(spec)

    def test_combined_preview_clips_tiles_to_field_without_trim_guide(self):
        svg = "{http://www.w3.org/2000/svg}"
        for shape, borders in (
            ("rectangle", [BorderBand(5, "#003300")]),
            ("oval", [BorderBand(5, "#003300")]),
            ("circle", []),
        ):
            with self.subTest(shape=shape):
                spec = LayoutSpec(
                    shape_kind=shape, width=100, height=80, borders=borders,
                    bleed_margin=30, min_tile_edge=25, ngen=2,
                )
                result = build_layout(spec)
                root = ElementTree.fromstring(render_combined_preview_svg(spec, result))
                clip = root.find(f".//{svg}clipPath[@id='field_clip']")
                self.assertIsNotNone(clip)
                self.assertEqual(clip.find(f"{svg}path").get("d"), poly_to_svg_d(result.field))
                tiles = root.find(f".//{svg}g[@id='veneer_tiles']")
                self.assertEqual(tiles.get("clip-path"), "url(#field_clip)")
                self.assertIsNone(root.find(f".//{svg}g[@id='hand_trim_guide']"))
                self.assertEqual(float(root.get("width").removesuffix("mm")), 140)
                self.assertEqual(
                    float(root.get("height").removesuffix("mm")),
                    140 if shape == "circle" else 120,
                )

    def test_svg_writers_preserve_existing_files_when_rendering_fails(self):
        spec = LayoutSpec(shape_kind="rectangle", width=120, height=100, min_tile_edge=25)
        result = build_layout(spec)
        writers = (
            ("render_borders_svg", write_borders_svg),
            ("render_tiles_bleed_svg", write_tiles_bleed_svg),
            ("render_combined_preview_svg", write_combined_preview_svg),
        )
        with tempfile.TemporaryDirectory() as temporary_directory:
            path = Path(temporary_directory) / "existing.svg"
            for renderer, writer in writers:
                with self.subTest(renderer=renderer):
                    path.write_text("existing", encoding="utf-8")
                    with patch(f"penroseparquetry.layout.{renderer}", side_effect=ValueError("render")):
                        with self.assertRaisesRegex(ValueError, "render"):
                            writer(str(path), spec, result)
                    self.assertEqual(path.read_text(encoding="utf-8"), "existing")


if __name__ == "__main__":
    unittest.main()
