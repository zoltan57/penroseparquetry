"""Geometric and matching-rule checks for the P2 generator."""

import math
import unittest
from unittest.mock import patch

from shapely.affinity import rotate
from shapely.geometry import LineString, Point
from shapely.ops import unary_union


PHI = (1 + math.sqrt(5)) / 2


def vertex_matching(tiles, edge):
    colors = {}
    for kind, polygon in tiles:
        vertices = list(polygon.exterior.coords)[:-1]
        lengths = [math.dist(vertices[i], vertices[(i + 1) % 4]) for i in range(4)]
        for i, vertex in enumerate(vertices):
            axis_vertex = math.isclose(lengths[i - 1], lengths[i], rel_tol=1e-7)
            green = axis_vertex == (kind == "p2_kite")
            key = tuple(round(coordinate / edge, 7) for coordinate in vertex)
            colors.setdefault(key, []).append(green)
    conflicts = {key for key, values in colors.items() if len(set(values)) > 1}
    shared = sum(len(values) > 1 for values in colors.values())
    return conflicts, shared


class P2TilingTests(unittest.TestCase):
    def test_profiled_edges_match_for_both_p2_lengths(self):
        from penroseparquetry.p2_tiling import _inflate, _profiled_edges, _seed

        for seed in ("sun", "star"):
            tiles = _seed(seed)
            for _ in range(3):
                tiles = _inflate(tiles)
            for style in ("parabolic", "spike", "puzzle", "spikes-and-arcs"):
                with self.subTest(seed=seed, style=style):
                    shared = {}
                    for tile in tiles:
                        for points in _profiled_edges(tile, 1, 1 + 0j, style):
                            key = tuple(sorted(
                                (round(point.real, 7), round(point.imag, 7))
                                for point in (points[0], points[-1])
                            ))
                            shared.setdefault(key, []).append(
                                LineString([(point.real, point.imag) for point in points])
                            )
                    lengths = set()
                    for profiles in shared.values():
                        self.assertLessEqual(len(profiles), 2)
                        if len(profiles) == 2:
                            self.assertLess(profiles[0].hausdorff_distance(profiles[1]), 1e-7)
                            endpoints = list(profiles[0].coords)
                            lengths.add(round(math.dist(endpoints[0], endpoints[-1]), 6))
                    self.assertEqual(lengths, {1.0, round(PHI, 6)})

    def test_profiled_tiles_cover_target_without_overlaps(self):
        from penroseparquetry.p2_tiling import generate_p2

        for seed in ("sun", "star"):
            for style in ("parabolic", "spike", "puzzle", "spikes-and-arcs"):
                with self.subTest(seed=seed, style=style):
                    tiles, edge, _ = generate_p2(
                        25, 70, ngen=3, seed_kind=seed, rotation_deg=23,
                        profile_kind=style,
                    )
                    polygons = [polygon for _, polygon in tiles]
                    coverage = unary_union(polygons)
                    self.assertTrue(all(poly.is_valid and not poly.is_empty for poly in polygons))
                    self.assertLess(Point(0, 0).buffer(70).difference(coverage).area, edge**2 * 1e-8)
                    self.assertLess(sum(poly.area for poly in polygons) - coverage.area, edge**2 * 1e-8)

    def test_seed_motifs_are_five_complete_tiles(self):
        from penroseparquetry.p2_tiling import generate_p2

        for seed, expected in (("sun", "p2_kite"), ("star", "p2_dart")):
            with self.subTest(seed=seed):
                tiles, edge, generations = generate_p2(25, 1, ngen=0, seed_kind=seed)
                self.assertEqual((edge, generations), (25, 0))
                self.assertEqual([kind for kind, _ in tiles], [expected] * 5)

    def test_both_seeds_generate_valid_tiles_that_cover_the_target(self):
        from penroseparquetry.p2_tiling import generate_p2

        for seed in ("sun", "star"):
            with self.subTest(seed=seed):
                tiles, edge, generations = generate_p2(10, 80, ngen=4, seed_kind=seed)
                self.assertEqual(generations, 4)
                self.assertEqual({kind for kind, _ in tiles}, {"p2_kite", "p2_dart"})
                polygons = [polygon for _, polygon in tiles]
                coverage = unary_union(polygons)
                self.assertLess(Point(0, 0).buffer(80).difference(coverage).area, 1e-5)
                self.assertLess(sum(poly.area for poly in polygons) - coverage.area, 1e-5)

                edges = {}
                for kind, poly in tiles:
                    self.assertTrue(poly.is_valid)
                    vertices = list(poly.exterior.coords)[:-1]
                    self.assertEqual(len(vertices), 4)
                    lengths = [
                        math.dist(vertices[i], vertices[(i + 1) % 4])
                        for i in range(4)
                    ]
                    self.assertEqual(
                        sum(math.isclose(length, edge, rel_tol=1e-7) for length in lengths), 2
                    )
                    self.assertTrue(all(
                        math.isclose(length, edge, rel_tol=1e-7)
                        or math.isclose(length, PHI * edge, rel_tol=1e-7)
                        for length in lengths
                    ))
                    expected_area = edge**2 * (
                        PHI**2 * math.sin(math.pi / 5)
                        if kind == "p2_kite"
                        else math.sin(3 * math.pi / 5)
                    )
                    self.assertAlmostEqual(poly.area / expected_area, 1.0, places=7)
                    for i, vertex in enumerate(vertices):
                        key = tuple(round(coordinate / edge, 7) for coordinate in vertex)
                        next_vertex = vertices[(i + 1) % 4]
                        next_key = tuple(round(coordinate / edge, 7) for coordinate in next_vertex)
                        edge_key = tuple(sorted((key, next_key)))
                        edges.setdefault(edge_key, []).append(LineString((vertex, next_vertex)))
                for segments in edges.values():
                    self.assertLessEqual(len(segments), 2)
                    if len(segments) == 1:
                        midpoint = segments[0].interpolate(0.5, normalized=True)
                        self.assertLess(midpoint.distance(coverage.boundary), edge * 1e-6)

    def test_vertex_matching_through_generations_and_rotation(self):
        from penroseparquetry.p2_tiling import generate_p2

        for seed in ("sun", "star"):
            for generation in range(5):
                for rotation in (0, 23):
                    with self.subTest(seed=seed, generation=generation, rotation=rotation):
                        tiles, edge, actual = generate_p2(
                            10, 1000, ngen=generation, seed_kind=seed, rotation_deg=rotation
                        )
                        self.assertEqual(actual, generation)
                        conflicts, shared = vertex_matching(tiles, edge)
                        self.assertGreater(shared, 0)
                        self.assertFalse(conflicts)

    def test_vertex_matching_detects_forbidden_edge_join(self):
        from penroseparquetry.p2_tiling import generate_p2

        tiles, edge, _ = generate_p2(25, 1, ngen=0, seed_kind="sun")
        kind, kite = tiles[0]
        start, end = list(kite.exterior.coords)[:2]
        midpoint = ((start[0] + end[0]) / 2, (start[1] + end[1]) / 2)
        reversed_kite = rotate(kite, 180, origin=midpoint)
        self.assertLess(kite.intersection(reversed_kite).area, edge**2 * 1e-8)
        conflicts, shared = vertex_matching([(kind, kite), (kind, reversed_kite)], edge)
        self.assertEqual((len(conflicts), shared), (2, 2))

    def test_rotation_and_invalid_inputs(self):
        from penroseparquetry.p2_tiling import generate_p2

        original, edge, count = generate_p2(25, 60, ngen=3, seed_kind="sun")
        turned, turned_edge, turned_count = generate_p2(
            25, 60, ngen=3, seed_kind="sun", rotation_deg=23
        )
        self.assertEqual((edge, count), (turned_edge, turned_count))
        for (kind, polygon), (turned_kind, turned_polygon) in zip(original, turned):
            self.assertEqual(kind, turned_kind)
            expected = rotate(polygon, 23, origin=(0, 0))
            self.assertLess(expected.symmetric_difference(turned_polygon).area, edge**2 * 1e-7)

        for kwargs in (
            {"target_radius": float("nan")},
            {"target_radius": -1},
            {"target_radius": 30, "seed_kind": "invalid"},
            {"target_radius": 30, "rotation_deg": float("inf")},
            {"target_radius": 30, "ngen": -1},
        ):
            with self.subTest(kwargs=kwargs), self.assertRaises(ValueError):
                generate_p2(25, **{"ngen": 2, **kwargs})
        tiles, edge, count = generate_p2(0, 30, ngen=2)
        self.assertEqual(count, 2)
        self.assertGreater(edge, 0)
        self.assertLess(Point(0, 0).buffer(30).difference(unary_union([p for _, p in tiles])).area, 1e-5)
        with patch("penroseparquetry.p2_tiling._MAX_TILES", 10):
            with self.assertRaisesRegex(ValueError, "P2 requested generations require more than"):
                generate_p2(1, 100, ngen=4, seed_kind="sun")


if __name__ == "__main__":
    unittest.main()
