"""Characterize current output, not the mathematical correctness of the tilings."""

import unittest
from collections import Counter
from typing import Literal

from shapely.affinity import rotate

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

    def test_p1_layout_characterization(self):
        result = self.layout("P1")

        self.assertEqual(result.field.bounds, (-55.0, -45.0, 55.0, 45.0))
        self.assertEqual(result.bleed_zone.bounds, (-65.0, -55.0, 65.0, 55.0))
        self.assertEqual(result.effective_tile_edge, 25)
        self.assertEqual(result.effective_ngen, 90)
        self.assertEqual((result.interior_count, result.overlap_count), (6, 24))
        self.assertEqual(
            Counter(tile.tile_type for tile in result.tiles),
            {"star": 1, "pentagon_a": 1, "diamond": 9, "pentagon_b": 4, "pentagon_c": 15},
        )
        star = next(tile for tile in result.tiles if tile.tile_type == "star")
        self.assertEqual(star.color, "#CC3333")
        self.assertTrue(star.full_interior)
        self.assertAlmostEqual(star.poly.area, 2150.6049, places=3)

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

    def test_p1_rotated_sun_layout_characterization(self):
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

        self.assertEqual((result.interior_count, result.overlap_count), (4, 26))
        self.assertEqual(result.effective_ngen, 82)
        seed = next(tile for tile in result.tiles if tile.tile_type == "pentagon_a")
        for actual, expected in zip(seed.poly.bounds, (-30.3382, -7.3473, 10.1127, 31.1238)):
            self.assertAlmostEqual(actual, expected, places=4)
        self.assertTrue(seed.full_interior)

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
            self.assertLess(actual.symmetric_difference(expected).area, 1e-8)

    def test_p2_is_currently_unsupported(self):
        with self.assertRaisesRegex(ValueError, "Unsupported tiling_family: P2"):
            self.layout("P2")


if __name__ == "__main__":
    unittest.main()
