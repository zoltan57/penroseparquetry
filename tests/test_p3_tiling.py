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
    def test_profiled_edges_follow_matching_marks(self):
        from penroseparquetry.p3_tiling import _inflate, _profiled_edges, _seed
        from shapely.geometry import LineString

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
                    matches = 0
                    for profiles in shared.values():
                        self.assertLessEqual(len(profiles), 2)
                        if len(profiles) == 2:
                            matches += 1
                            self.assertLess(profiles[0].hausdorff_distance(profiles[1]), 1e-7)
                    self.assertGreater(matches, 0)

    def test_profiled_tiles_cover_target_without_overlaps(self):
        from penroseparquetry.p3_tiling import generate_p3

        for seed in ("sun", "star"):
            for style in ("parabolic", "spike", "puzzle", "spikes-and-arcs"):
                with self.subTest(seed=seed, style=style):
                    tiles, edge, _ = generate_p3(
                        25, 70, ngen=3, seed_kind=seed, rotation_deg=23,
                        profile_kind=style,
                    )
                    polygons = [polygon for _, polygon in tiles]
                    coverage = unary_union(polygons)
                    self.assertTrue(all(poly.is_valid and not poly.is_empty for poly in polygons))
                    self.assertLess(Point(0, 0).buffer(70).difference(coverage).area, edge**2 * 1e-8)
                    self.assertLess(sum(poly.area for poly in polygons) - coverage.area, edge**2 * 1e-8)

    def test_parabolic_rounding_does_not_exhaust_tile_limit(self):
        from penroseparquetry.p3_tiling import generate_p3

        tiles, edge, generations = generate_p3(
            25.4, 277.0, ngen=8, seed_kind="star", profile_kind="parabolic",
            parabolic_intensity=30, parabolic_apex=50, sun_coloring=True,
        )
        polygons = [polygon for _, polygon in tiles]
        coverage = unary_union(polygons)
        self.assertEqual(generations, 5)
        self.assertEqual(edge, 25.4)
        self.assertLess(Point(0, 0).buffer(277).difference(coverage).area, edge**2 * 1e-8)
        self.assertLess(sum(poly.area for poly in polygons) - coverage.area, edge**2 * 1e-8)

    def test_seed_motifs_are_complete_rhombs(self):
        from penroseparquetry.p3_tiling import generate_p3

        for seed in ("star", "sun"):
            with self.subTest(seed=seed):
                tiles, edge, generations = generate_p3(25, 1, ngen=0, seed_kind=seed)
                self.assertEqual((edge, generations), (25, 0))
                self.assertEqual([tile_kind for tile_kind, _ in tiles], ["p3_thick"] * 5)

    def test_optional_sun_coloring_splits_thick_rhombs(self):
        from penroseparquetry.p3_tiling import generate_p3

        plain, _, _ = generate_p3(25, 100, ngen=4, seed_kind="star")
        highlighted, _, _ = generate_p3(25, 100, ngen=4, seed_kind="star", sun_coloring=True)
        self.assertEqual(len(plain), len(highlighted))
        plain_kinds = {kind for kind, _ in plain}
        highlighted_kinds = {kind for kind, _ in highlighted}
        self.assertEqual(plain_kinds, {"p3_thick", "p3_thin"})
        self.assertIn("p3_thick_sun_white", highlighted_kinds)
        self.assertIn("p3_thick_sun_black", highlighted_kinds)
        self.assertIn("p3_thick", highlighted_kinds)

    def test_vertex_valence_excludes_incomplete_junctions(self):
        from penroseparquetry.p3_tiling import _inflate, _point_key, _seed, _vertex_valences

        tiles = _seed("sun")
        center = _point_key(0j)
        self.assertEqual(_vertex_valences(tiles)[center], 5)
        self.assertNotIn(center, _vertex_valences(tiles[:-1]))
        for seed in ("sun", "star"):
            patch = _seed(seed)
            for _ in range(5):
                patch = _inflate(patch)
            self.assertEqual(set(_vertex_valences(patch).values()), {3, 4, 5, 6, 7})

    def test_color_rules_are_stable_across_rotation_and_profiles(self):
        from penroseparquetry.p3_tiling import generate_p3

        for seed in ("sun", "star"):
            for rule in ("orientation_coloring", "vertex_coloring"):
                with self.subTest(seed=seed, rule=rule):
                    baseline, _, generation = generate_p3(
                        25, 70, ngen=4, seed_kind=seed,
                        orientation_coloring=rule == "orientation_coloring",
                        vertex_coloring=rule == "vertex_coloring",
                    )
                    transformed, _, other_generation = generate_p3(
                        25, 70, ngen=4, seed_kind=seed, rotation_deg=23,
                        profile_kind="parabolic",
                        orientation_coloring=rule == "orientation_coloring",
                        vertex_coloring=rule == "vertex_coloring",
                    )
                    self.assertEqual(generation, other_generation)
                    self.assertEqual([kind for kind, _ in baseline], [kind for kind, _ in transformed])
                    kinds = {kind for kind, _ in baseline}
                    if rule == "orientation_coloring":
                        self.assertEqual({kind.rsplit("_", 1)[-1] for kind in kinds}, set("12345"))
                        self.assertTrue(all("_orientation_" in kind for kind in kinds))
                    else:
                        self.assertTrue(any("_vertex_" in kind for kind in kinds))

    def test_color_priority_selects_first_matching_rule(self):
        from penroseparquetry.p3_tiling import generate_p3

        def classified(priority):
            return generate_p3(
                25, 100, ngen=4, sun_coloring=True, orientation_coloring=True,
                vertex_coloring=True, color_priority=priority,
            )[0]

        sun_first = classified(("sun", "vertex", "orientation"))
        orientation_first = classified(("orientation", "sun", "vertex"))
        vertex_first = classified(("vertex", "sun", "orientation"))
        self.assertTrue(any(kind.startswith("p3_thick_sun_") for kind, _ in sun_first))
        self.assertTrue(all("_orientation_" in kind for kind, _ in orientation_first))
        self.assertTrue(any(
            sun.startswith("p3_thick_sun_") and "_vertex_" in vertex
            for (sun, _), (vertex, _) in zip(sun_first, vertex_first)
        ))
        with self.assertRaisesRegex(ValueError, "exactly once"):
            generate_p3(25, 100, ngen=4, color_priority=("sun", "sun", "vertex"))

    def test_vertex_coloring_falls_through_when_no_junction_is_complete(self):
        from penroseparquetry.p3_tiling import generate_p3

        vertex_only, _, _ = generate_p3(25, 100, ngen=5, seed_kind="sun", vertex_coloring=True)
        combined, _, _ = generate_p3(
            25, 100, ngen=5, seed_kind="sun", vertex_coloring=True,
            orientation_coloring=True, color_priority=("vertex", "orientation", "sun"),
        )
        fallback = [
            combined_kind for (kind, _), (combined_kind, _) in zip(vertex_only, combined)
            if kind in ("p3_thick", "p3_thin")
        ]
        self.assertTrue(fallback)
        self.assertTrue(all("_orientation_" in kind for kind in fallback))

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
            "build_layout(LayoutSpec(shape_kind='circle', width=100, height=100, min_tile_edge=25, tiling_family='P3')); "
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

    def test_parabolic_tiles_cover_target_without_overlaps_for_both_seeds(self):
        from penroseparquetry.p3_tiling import generate_p3

        for seed in ("sun", "star"):
            for rotation in (0, 23):
                with self.subTest(seed=seed, rotation=rotation):
                    tiles, edge, _ = generate_p3(
                        25, 80, ngen=4, seed_kind=seed,
                        rotation_deg=rotation, parabolic=True,
                    )
                    polygons = [polygon for _, polygon in tiles]
                    coverage = unary_union(polygons)
                    self.assertTrue(all(poly.is_valid and not poly.is_empty for poly in polygons))
                    self.assertGreater(min(len(poly.exterior.coords) for poly in polygons), 5)
                    self.assertLess(Point(0, 0).buffer(80).difference(coverage).area, edge**2 * 1e-8)
                    self.assertLess(sum(poly.area for poly in polygons) - coverage.area, edge**2 * 1e-8)
                    self.assertEqual(len(coverage.interiors), 0)

    def test_parabolic_profiles_match_shared_marked_edges(self):
        from penroseparquetry.p3_tiling import _inflate, _parabolic_edges, _seed
        from shapely.geometry import LineString

        for seed in ("sun", "star"):
            tiles = _seed(seed)
            for _ in range(3):
                tiles = _inflate(tiles)
            edges = {}
            for tile in tiles:
                for points in _parabolic_edges(tile, 1.0, 1 + 0j):
                    key = tuple(sorted(
                        (round(point.real, 7), round(point.imag, 7))
                        for point in (points[0], points[-1])
                    ))
                    edges.setdefault(key, []).append(LineString([(p.real, p.imag) for p in points]))
            shared = 0
            for profiles in edges.values():
                self.assertLessEqual(len(profiles), 2)
                if len(profiles) == 2:
                    shared += 1
                    self.assertLess(profiles[0].hausdorff_distance(profiles[1]), 1e-7)
            self.assertGreater(shared, 0)

    def test_parabolic_profiles_distinguish_incompatible_markings(self):
        from penroseparquetry.p3_tiling import _inflate, _parabolic_edges, _seed
        from shapely.geometry import LineString, Polygon

        candidates = {}
        for seed in ("sun", "star"):
            for tile in _inflate(_seed(seed)):
                winding = Polygon([(p.real, p.imag) for p in tile.vertices()]).exterior.is_ccw
                candidates.setdefault((tile.kind, winding), tile)

        profiles = []
        for (kind, winding), tile in candidates.items():
            for index, points in enumerate(_parabolic_edges(tile, 1, 1 + 0j)):
                start, end = points[0], points[-1]
                normalized = [(p - start) / (end - start) for p in points]
                direction = -1 if (
                    index == 3 or (index == 1 and kind == "p3_thick")
                    or (index == 2 and kind == "p3_thin")
                ) else 1
                profiles.append((index in (0, 3), winding, direction, normalized))

        for first in profiles:
            for second in profiles:
                first_class, first_winding, first_direction, first_points = first
                second_class, second_winding, second_direction, second_points = second
                if first_winding == second_winding:
                    second_points = [1 - point for point in second_points]
                    second_direction *= -1
                left = LineString([(p.real, p.imag) for p in first_points])
                right = LineString([(p.real, p.imag) for p in second_points])
                matching = first_class == second_class and first_direction == second_direction
                distance = left.hausdorff_distance(right)
                if matching:
                    self.assertLess(distance, 1e-7)
                else:
                    self.assertGreater(distance, 0.001)

    def test_parabolic_polyline_stays_within_documented_curve_tolerance(self):
        from penroseparquetry.p3_tiling import _inflate, _parabolic_edges, _seed
        from shapely.geometry import LineString

        for tile in _inflate(_seed("sun")):
            for points in _parabolic_edges(tile, 25, complex(math.cos(0.4), math.sin(0.4))):
                line = LineString([(p.real, p.imag) for p in points])
                start, end = points[0], points[-1]
                middle = points[(len(points) - 1) // 2]
                control = 2 * middle - (start + end) / 2
                steps = len(points) - 1
                for index in range(steps):
                    t = (index + 0.5) / steps
                    point = (1 - t) ** 2 * start + 2 * (1 - t) * t * control + t**2 * end
                    self.assertLessEqual(
                        line.distance(Point(point.real, point.imag)),
                        abs(end - start) * 0.00006,
                    )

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
        tiles, edge, count = generate_p3(0, 30, ngen=2)
        self.assertEqual(count, 2)
        self.assertGreater(edge, 0)
        self.assertLess(Point(0, 0).buffer(30).difference(unary_union([p for _, p in tiles])).area, 1e-5)
        with patch("penroseparquetry.p3_tiling._MAX_TILES", 10):
            with self.assertRaisesRegex(ValueError, "P3 requested generations require more than"):
                generate_p3(1, 100, ngen=4, seed_kind="star")


if __name__ == "__main__":
    unittest.main()
