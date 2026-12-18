"""Geometric checks for the P3 rhomb generator."""

import math
import subprocess
import sys
import unittest
from unittest.mock import patch

from shapely.affinity import rotate
from shapely.geometry import Point
from shapely.ops import unary_union


class P3TilingTests(unittest.TestCase):
    def test_seed_motifs_are_complete_rhombs(self):
        from penroseparquetry.p3_tiling import generate_p3

        for seed in ("star", "sun"):
            with self.subTest(seed=seed):
                tiles, edge, generations = generate_p3(25, 1, ngen=0, seed_kind=seed)
                self.assertEqual((edge, generations), (25, 0))
                self.assertEqual([tile_kind for tile_kind, _ in tiles], ["p3_thick"] * 5)

    def test_subdivision_preserves_vertex_and_arrow_matching(self):
        from penroseparquetry.p3_tiling import _inflate, _seed

        def point_key(point):
            return round(point.real, 7), round(point.imag, 7)

        for seed in ("sun", "star"):
            tiles = _seed(seed)
            for generation in range(4):
                with self.subTest(seed=seed, generation=generation):
                    colors = {}
                    arrows = {}
                    for tile in tiles:
                        for point, color in (
                            (tile.white, "white"), (tile.black, "black"),
                            (tile.apex, "black"), (tile.opposite(), "black"),
                        ):
                            colors.setdefault(point_key(point), set()).add(color)
                        for point in (tile.apex, tile.opposite()):
                            start, end = (
                                (tile.black, point) if tile.kind == "p3_thick"
                                else (point, tile.black)
                            )
                            arrow = point_key(start), point_key(end)
                            arrows.setdefault(tuple(sorted(arrow)), set()).add(arrow)
                    self.assertTrue(all(len(values) == 1 for values in colors.values()))
                    self.assertTrue(all(len(values) == 1 for values in arrows.values()))
                tiles = _inflate(tiles)

    def test_seeds_produce_distinct_patterns(self):
        from penroseparquetry.p3_tiling import _inflate, _seed, _tile_key

        star = {_tile_key(tile) for tile in _inflate(_seed("star"))}
        sun = {_tile_key(tile) for tile in _inflate(_seed("sun"))}
        self.assertNotEqual(star, sun)

    def test_layout_does_not_import_legacy_engine(self):
        code = (
            "import sys; "
            "from penroseparquetry.layout import LayoutSpec, build_layout; "
            "build_layout(LayoutSpec(shape_kind='circle', width=100, height=100, tiling_family='P3')); "
            "assert 'penroseparquetry.penrose' not in sys.modules; "
            "assert 'penroseparquetry.p3_legacy' not in sys.modules"
        )
        result = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, timeout=60)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_both_seeds_generate_edge_to_edge_rhombs_covering_the_target(self):
        from penroseparquetry.p3_tiling import generate_p3

        for seed in ("sun", "star"):
            with self.subTest(seed=seed):
                tiles, edge, _ = generate_p3(10, 80, ngen=4, seed_kind=seed)
                self.assertEqual({kind for kind, _ in tiles}, {"p3_thick", "p3_thin"})
                polygons = [polygon for _, polygon in tiles]
                coverage = unary_union(polygons)
                self.assertLess(Point(0, 0).buffer(80).difference(coverage).area, 1e-5)
                self.assertLess(sum(poly.area for poly in polygons) - coverage.area, 1e-5)
                edges = {}
                for kind, polygon in tiles:
                    self.assertTrue(polygon.is_valid)
                    vertices = list(polygon.exterior.coords)[:-1]
                    self.assertEqual(len(vertices), 4)
                    for i, vertex in enumerate(vertices):
                        other = vertices[(i + 1) % 4]
                        self.assertAlmostEqual(math.dist(vertex, other) / edge, 1, places=7)
                        key = tuple(sorted((
                            tuple(round(value / edge, 7) for value in vertex),
                            tuple(round(value / edge, 7) for value in other),
                        )))
                        edges.setdefault(key, []).append(Point(
                            (vertex[0] + other[0]) / 2, (vertex[1] + other[1]) / 2
                        ))
                    angle = 2 * math.pi / 5 if kind == "p3_thick" else math.pi / 5
                    self.assertAlmostEqual(polygon.area / (edge**2 * math.sin(angle)), 1, places=7)
                for midpoints in edges.values():
                    self.assertLessEqual(len(midpoints), 2)
                    if len(midpoints) == 1:
                        self.assertLess(midpoints[0].distance(coverage.boundary), edge * 1e-6)

    def test_rotation_invalid_inputs_and_resource_limit(self):
        from penroseparquetry.p3_tiling import generate_p3

        original, edge, count = generate_p3(25, 60, ngen=3, seed_kind="star")
        turned, turned_edge, turned_count = generate_p3(
            25, 60, ngen=3, seed_kind="star", rotation_deg=23
        )
        self.assertEqual((edge, count), (turned_edge, turned_count))
        for (kind, polygon), (turned_kind, turned_polygon) in zip(original, turned):
            self.assertEqual(kind, turned_kind)
            self.assertLess(
                rotate(polygon, 23, origin=(0, 0)).symmetric_difference(turned_polygon).area,
                edge**2 * 1e-7,
            )
        for kwargs in (
            {"target_radius": float("nan")},
            {"target_radius": -1},
            {"target_radius": 30, "seed_kind": "invalid"},
            {"target_radius": 30, "rotation_deg": float("inf")},
            {"target_radius": 30, "ngen": -1},
        ):
            with self.subTest(kwargs=kwargs), self.assertRaises(ValueError):
                generate_p3(25, **{"ngen": 2, **kwargs})
        with self.assertRaises(ValueError):
            generate_p3(0, 30, ngen=2)
        with patch("penroseparquetry.p3_tiling._MAX_TILES", 10):
            with self.assertRaisesRegex(ValueError, "P3 requested generations require more than"):
                generate_p3(1, 100, ngen=4, seed_kind="star")


if __name__ == "__main__":
    unittest.main()
