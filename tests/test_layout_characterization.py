"""Characterize current output, not the mathematical correctness of the tilings."""

import unittest
from collections import Counter
from typing import Literal

from shapely.affinity import rotate
from shapely.geometry import Point
from shapely.ops import unary_union

from penroseparquetry.layout import BorderBand, LayoutResult, LayoutSpec, build_layout
from penroseparquetry.p1_tiling import generate_p1_by_segment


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
                tile_edge=25,
                min_tile_edge=25,
                ngen=2,
                tiling_family=family,
            )
        )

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

    def test_p3_layout_characterization(self):
        result = self.layout("P3")

        self.assertEqual(result.field.bounds, (-55.0, -45.0, 55.0, 45.0))
        self.assertEqual(result.effective_tile_edge, 25)
        self.assertEqual(result.effective_ngen, 4)
        self.assertEqual((result.interior_count, result.overlap_count), (11, 27))
        self.assertEqual(
            Counter(tile.tile_type for tile in result.tiles),
            {"p3_thick": 26, "p3_thin": 12},
        )
        colors = {tile.tile_type: tile.color for tile in result.tiles}
        self.assertEqual(colors, {"p3_thick": "#003366", "p3_thin": "#FFFF00"})
        self.assertTrue(all(tile.poly.is_valid and not tile.poly.is_empty for tile in result.tiles))

    def test_p1_rotated_sun_layout_covers_bleed(self):
        result = build_layout(
            LayoutSpec(
                shape_kind="rectangle",
                width=100,
                height=100,
                units="mm",
                borders=[],
                bleed_margin=10,
                tile_edge=25,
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
                tile_edge=25,
                min_tile_edge=25,
                ngen=2,
                tiling_family="P3",
                seed_kind="sun",
                rotation_deg=36,
            )
        )

        self.assertEqual((result.interior_count, result.overlap_count), (5, 33))
        self.assertEqual(result.effective_ngen, 4)
        first = result.tiles[0]
        self.assertEqual(first.tile_type, "p3_thick")
        for actual, expected in zip(first.poly.bounds, (45.2254, 47.5528, 85.6763, 76.9421)):
            self.assertAlmostEqual(actual, expected, places=4)

    def test_p1_generator_supports_rotation(self):
        unrotated, edge, count = generate_p1_by_segment(25, 30, seed_kind="sun")
        rotated, rotated_edge, rotated_count = generate_p1_by_segment(
            25, 30, seed_kind="sun", rotation_deg=36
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
                tiles, edge, generations = generate_p1_by_segment(25, 80, seed_kind=seed)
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
                tiles, _, generations = generate_p1_by_segment(25, 1, seed_kind=seed)
                self.assertEqual(generations, 0)
                self.assertEqual(len(tiles), 1)
                self.assertLess(tiles[0][1].centroid.distance(Point(0, 0)), 1e-7)

    def test_p1_respects_minimum_edge(self):
        tiles, edge, _ = generate_p1_by_segment(10, 1, min_segment_length=25)
        self.assertEqual(edge, 25)
        self.assertEqual(len(tiles), 1)

    def test_p1_rejects_invalid_generator_options(self):
        for kwargs in (
            {"target_radius": float("nan")},
            {"target_radius": -1},
            {"target_radius": 30, "seed_kind": "invalid"},
            {"target_radius": 30, "rotation_deg": float("inf")},
            {"target_radius": 30, "min_segment_length": 0},
        ):
            with self.subTest(kwargs=kwargs), self.assertRaises(ValueError):
                generate_p1_by_segment(25, **kwargs)

    def test_p2_is_currently_unsupported(self):
        with self.assertRaisesRegex(ValueError, "Unsupported tiling_family: P2"):
            self.layout("P2")


if __name__ == "__main__":
    unittest.main()
