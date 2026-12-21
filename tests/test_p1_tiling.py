"""Geometric checks for P1 tiling composition patches."""

import cmath
import math
import unittest

from shapely import set_precision
from shapely.geometry import LineString, Point, Polygon
from shapely.ops import unary_union

from penroseparquetry.p1_tiling import (
    MarkedTile,
    decompose,
    decompose_boat,
    decompose_diamond,
    decompose_pentagon,
    decompose_star,
)


PHI = (1 + math.sqrt(5)) / 2


def pentagon(edge: float) -> tuple[complex, ...]:
    radius = edge / (2 * math.sin(math.pi / 5))
    return tuple(cmath.rect(radius, math.pi / 2 + i * 2 * math.pi / 5) for i in range(5))


def star(edge: float) -> tuple[complex, ...]:
    inner = edge / (2 * PHI * math.sin(math.pi / 5))
    return tuple(
        cmath.rect(inner * (PHI**2 if i % 2 == 0 else 1), math.pi / 2 + i * math.pi / 5)
        for i in range(10)
    )


def boat(edge: float) -> tuple[complex, ...]:
    points = star(edge)
    left = points[2] + cmath.rect(edge, -math.pi / 5)
    return (points[0], points[1], points[2], left, left + edge, points[8], points[9])


def diamond(edge: float) -> tuple[complex, ...]:
    turn = cmath.rect(edge, 4 * math.pi / 5)
    return (0j, complex(edge), edge + turn, turn)


def place_on_edge(vertices, edge_index, start, end):
    a = vertices[edge_index]
    b = vertices[(edge_index + 1) % len(vertices)]
    transform = (end - start) / (b - a)
    return tuple(start + (vertex - a) * transform for vertex in vertices)


def polygon(tile):
    return set_precision(
        Polygon([(vertex.real, vertex.imag) for vertex in tile.vertices]), 1e-9
    )


class PentagonDecompositionTests(unittest.TestCase):
    def assert_patch_valid(self, tiles):
        polygons = [polygon(tile) for tile in tiles]
        self.assertTrue(all(poly.is_valid and poly.area > 0 for poly in polygons))
        self.assertAlmostEqual(sum(poly.area for poly in polygons), unary_union(polygons).area)

        edges = {}
        for tile in tiles:
            for index, start in enumerate(tile.vertices):
                end = tile.vertices[(index + 1) % len(tile.vertices)]
                key = tuple(sorted((self.point_key(start), self.point_key(end))))
                edges.setdefault(key, []).append(tile.edge_labels[index])
        for labels in edges.values():
            self.assertLessEqual(len(labels), 2)
            if len(labels) == 2:
                self.assertEqual(labels[0][1:], labels[1][1:])
                self.assertNotEqual(labels[0][0], labels[1][0])

    @staticmethod
    def point_key(point):
        return (round(point.real, 8), round(point.imag, 8))

    def test_pentagon_patches_have_matching_edges_and_scaled_tiles(self):
        parent = pentagon(PHI**2)
        for kind, diamonds in (("p1_pentagon_a", 0), ("p1_pentagon_b", 1), ("p1_pentagon_c", 2)):
            with self.subTest(kind=kind):
                tiles = decompose_pentagon(kind, parent)
                self.assertEqual(sum(tile.tile_type == "p1_diamond" for tile in tiles), diamonds)
                self.assertEqual(sum(tile.tile_type.startswith("p1_pentagon") for tile in tiles), 6)
                self.assert_patch_valid(tiles)
                for tile in tiles:
                    for i, vertex in enumerate(tile.vertices):
                        self.assertAlmostEqual(abs(vertex - tile.vertices[(i + 1) % len(tile.vertices)]), 1)

    def test_adjacent_parent_patches_join_without_overlap_or_a_seam_gap(self):
        parent = pentagon(PHI**2)
        neighbor = place_on_edge(pentagon(PHI**2), 2, parent[1], parent[0])
        tiles = decompose_pentagon("p1_pentagon_a", parent) + decompose_pentagon(
            "p1_pentagon_b", neighbor
        )
        self.assert_patch_valid(tiles)
        seam = LineString(
            [
                (parent[0].real * 0.8 + parent[1].real * 0.2, parent[0].imag * 0.8 + parent[1].imag * 0.2),
                (parent[0].real * 0.2 + parent[1].real * 0.8, parent[0].imag * 0.2 + parent[1].imag * 0.8),
            ]
        ).buffer(0.1)
        self.assertLess(seam.difference(unary_union([polygon(tile) for tile in tiles])).area, 1e-8)

    def test_star_patch_and_adjacent_pentagon_have_matching_children(self):
        parent = star(PHI**2)
        neighbor = place_on_edge(pentagon(PHI**2), 0, parent[1], parent[0])
        star_tiles = decompose_star(parent)
        self.assertEqual(
            [
                sum(tile.tile_type == kind for tile in star_tiles)
                for kind in ("p1_star", "p1_pentagon_c", "p1_boat")
            ],
            [1, 5, 5],
        )
        tiles = star_tiles + decompose_pentagon("p1_pentagon_c", neighbor)
        self.assert_patch_valid(tiles)
        seam_points = (parent[0] * 0.8 + parent[1] * 0.2, parent[0] * 0.2 + parent[1] * 0.8)
        seam = LineString([(point.real, point.imag) for point in seam_points])
        self.assertLess(
            seam.buffer(0.1).difference(unary_union([polygon(tile) for tile in tiles])).area,
            1e-8,
        )

    def test_two_generations_preserve_matching_and_central_coverage(self):
        parent = pentagon(PHI**4)
        first = decompose_pentagon("p1_pentagon_a", parent)
        tiles = tuple(child for tile in first for child in decompose_pentagon(tile.tile_type, tile.vertices))
        self.assert_patch_valid(tiles)
        core = Polygon([(vertex.real, vertex.imag) for vertex in parent]).buffer(-3)
        self.assertGreater(core.area, 0)
        self.assertLess(core.difference(unary_union([polygon(tile) for tile in tiles])).area, 1e-8)

    def test_boat_and_diamond_patches_join_to_pentagon_neighbors(self):
        cases = (
            (boat(PHI**2), decompose_boat, 0, "p1_pentagon_c", 0, (1, 3, 3)),
            (boat(PHI**2), decompose_boat, 3, "p1_pentagon_c", 2, (1, 3, 3)),
            (diamond(PHI**2), decompose_diamond, 0, "p1_pentagon_c", 2, (1, 1, 1)),
            (diamond(PHI**2), decompose_diamond, 2, "p1_pentagon_b", 3, (1, 1, 1)),
        )
        for parent, split, edge_index, neighbor_kind, neighbor_edge, counts in cases:
            with self.subTest(split=split.__name__, edge=edge_index):
                start = parent[edge_index]
                end = parent[(edge_index + 1) % len(parent)]
                neighbor = place_on_edge(pentagon(PHI**2), neighbor_edge, end, start)
                patch = split(parent)
                self.assertEqual(
                    tuple(
                        sum(tile.tile_type == kind for tile in patch)
                        for kind in ("p1_star", "p1_pentagon_c", "p1_boat")
                    ),
                    counts,
                )
                tiles = patch + decompose_pentagon(neighbor_kind, neighbor)
                self.assert_patch_valid(tiles)
                seam_points = (start * 0.8 + end * 0.2, start * 0.2 + end * 0.8)
                seam = LineString([(point.real, point.imag) for point in seam_points]).buffer(0.1)
                self.assertLess(seam.difference(unary_union([polygon(tile) for tile in tiles])).area, 1e-8)

    def test_four_generations_from_star_use_all_shapes(self):
        tiles = (MarkedTile("p1_star", star(PHI**8), ("+1",) * 10),)
        for _ in range(4):
            tiles = tuple(child for tile in tiles for child in decompose(tile))
            self.assert_patch_valid(tiles)
        self.assertEqual({tile.tile_type for tile in tiles}, {
            "p1_pentagon_a", "p1_pentagon_b", "p1_pentagon_c", "p1_star", "p1_boat", "p1_diamond"
        })

    def test_profiled_edges_match_opposite_labels_and_distinguish_classes(self):
        from penroseparquetry.p1_tiling import _profiled_edge, make_seed

        profiles = []
        for edge_class in ("0", "1", "2"):
            forward = _profiled_edge(0j, 1 + 0j, f"+{edge_class}")
            reverse = _profiled_edge(1 + 0j, 0j, f"-{edge_class}")
            line = LineString([(point.real, point.imag) for point in forward])
            matching = LineString([(point.real, point.imag) for point in reverse])
            self.assertLess(line.hausdorff_distance(matching), 1e-10)
            for other in profiles:
                self.assertGreater(line.hausdorff_distance(other), 0.001)
            profiles.append(line)

        tiles = (make_seed("star", 1),)
        for _ in range(3):
            tiles = tuple(child for tile in tiles for child in decompose(tile))
        shared_edges = {}
        for tile in tiles:
            for index, start in enumerate(tile.vertices):
                end = tile.vertices[(index + 1) % len(tile.vertices)]
                label = tile.edge_labels[index]
                key = tuple(sorted((self.point_key(start), self.point_key(end))))
                points = _profiled_edge(start, end, label)
                line = LineString([(point.real, point.imag) for point in points])
                shared_edges.setdefault(key, []).append((label, line))
        classes = set()
        for edges in shared_edges.values():
            if len(edges) == 2:
                (first_label, first), (second_label, second) = edges
                self.assertEqual(first_label[1:], second_label[1:])
                self.assertNotEqual(first_label[0], second_label[0])
                self.assertLess(first.hausdorff_distance(second), 1e-7)
                classes.add(first_label[1:])
        self.assertEqual(classes, {"0", "1", "2"})

    def test_profiled_tiles_cover_target_without_overlaps(self):
        from penroseparquetry.p1_tiling import generate_p1

        for seed in ("sun", "star"):
            for rotation in (0, 23):
                with self.subTest(seed=seed, rotation=rotation):
                    tiles, edge, _ = generate_p1(
                        10, 80, ngen=4, seed_kind=seed,
                        rotation_deg=rotation, profiled=True,
                    )
                    polygons = [polygon for _, polygon in tiles]
                    coverage = unary_union(polygons)
                    self.assertTrue(all(poly.is_valid and not poly.is_empty for poly in polygons))
                    self.assertGreater(min(len(poly.exterior.coords) for poly in polygons), 5)
                    self.assertLess(Point(0, 0).buffer(80).difference(coverage).area, edge**2 * 1e-8)
                    self.assertLess(sum(poly.area for poly in polygons) - coverage.area, edge**2 * 1e-8)

    def test_selectable_profiles_match_shared_edges_and_have_distinct_shapes(self):
        from penroseparquetry.p1_tiling import _profiled_edge

        styles = {}
        for style in ("parabolic", "spike", "puzzle"):
            for edge_class in ("0", "1", "2"):
                with self.subTest(style=style, edge_class=edge_class):
                    forward = _profiled_edge(0j, 1 + 0j, f"+{edge_class}", style)
                    reverse = _profiled_edge(1 + 0j, 0j, f"-{edge_class}", style)
                    line = LineString([(point.real, point.imag) for point in forward])
                    self.assertLess(line.hausdorff_distance(
                        LineString([(point.real, point.imag) for point in reverse])
                    ), 1e-10)
                    if edge_class == "2":
                        styles[style] = line
        self.assertTrue(all(
            styles[first].hausdorff_distance(styles[second]) > 0.001
            for first, second in (("spike", "parabolic"), ("spike", "puzzle"), ("parabolic", "puzzle"))
        ))
        self.assertTrue(any(
            next_point[0] < point[0]
            for point, next_point in zip(styles["puzzle"].coords, list(styles["puzzle"].coords)[1:])
        ))
        peak = max(styles["parabolic"].coords, key=lambda point: abs(point[1]))
        self.assertLess(peak[0], 0.4)
        class_one = _profiled_edge(0j, 1 + 0j, "+1", "parabolic")
        self.assertGreater(max(class_one, key=lambda point: abs(point.imag)).real, 0.6)
        for index in range(32):
            t = (index + 0.5) / 32
            point = Point(0.2 * (1 - t) * t + t * t, -0.075 * 4 * t * (1 - t))
            self.assertLess(point.distance(styles["parabolic"]), 0.00023)

    def test_spikes_and_arcs_match_and_parabolic_intensity_changes_depth(self):
        from penroseparquetry.edge_profiles import profiled_edge

        spike = profiled_edge(0j, 1 + 0j, "+1", "spike")
        self.assertLess(next(point.real for point in spike if point.imag != 0), 0.5)
        self.assertGreater(sum(point.imag == 0 for point in spike), 2)
        for label in ("0", "1", "2"):
            forward = profiled_edge(0j, 1 + 0j, f"+{label}", "spikes-and-arcs")
            reverse = profiled_edge(1 + 0j, 0j, f"-{label}", "spikes-and-arcs")
            self.assertLess(
                LineString([(p.real, p.imag) for p in forward]).hausdorff_distance(
                    LineString([(p.real, p.imag) for p in reverse])
                ), 1e-10,
            )
        self.assertGreater(len(profiled_edge(0j, 1 + 0j, "+0", "spikes-and-arcs")), len(spike))
        for intensity in (50, 100, 150):
            curve = profiled_edge(0j, 1 + 0j, "+1", "parabolic", intensity)
            self.assertAlmostEqual(max(abs(p.imag) for p in curve), 0.055 * intensity / 100)

    def test_signed_parabolic_intensity_preserves_complementary_boundaries(self):
        from penroseparquetry.edge_profiles import (
            profiled_edge, validate_parabolic_apex, validate_parabolic_intensity,
        )

        for edge_class in ("0", "1", "2"):
            for apex in (25, 50, 75):
                with self.subTest(edge_class=edge_class, apex=apex):
                    positive = profiled_edge(0j, 1 + 0j, f"+{edge_class}", "parabolic", 100, apex)
                    negative = profiled_edge(0j, 1 + 0j, f"+{edge_class}", "parabolic", -100, apex)
                    reverse = profiled_edge(1 + 0j, 0j, f"-{edge_class}", "parabolic", -100, apex)
                    self.assertEqual(profiled_edge(0j, 1 + 0j, f"+{edge_class}", "parabolic", 0, apex), (0j, 1 + 0j))
                    for first, second in zip(positive, negative):
                        self.assertAlmostEqual(first.real, second.real)
                        self.assertAlmostEqual(first.imag, -second.imag)
                    for first, second in zip(negative, reversed(reverse)):
                        self.assertAlmostEqual(first.real, second.real)
                        self.assertAlmostEqual(first.imag, second.imag)
        for intensity in (-226, 226, float("nan")):
            with self.subTest(intensity=intensity), self.assertRaises(ValueError):
                validate_parabolic_intensity(intensity)
        for apex in (24, 76, float("nan")):
            with self.subTest(apex=apex), self.assertRaises(ValueError):
                validate_parabolic_apex(apex)

    def test_selectable_profiles_cover_target_without_overlaps(self):
        from penroseparquetry.p1_tiling import generate_p1

        for style in ("parabolic", "spike", "puzzle", "spikes-and-arcs"):
            for seed in ("sun", "star"):
                with self.subTest(style=style, seed=seed):
                    tiles, edge, _ = generate_p1(
                        10, 80, ngen=4, seed_kind=seed,
                        rotation_deg=23, profiled=True, profile_kind=style,
                    )
                    polygons = [polygon for _, polygon in tiles]
                    coverage = unary_union(polygons)
                    self.assertTrue(all(poly.is_valid and not poly.is_empty for poly in polygons))
                    self.assertLess(Point(0, 0).buffer(80).difference(coverage).area, edge**2 * 1e-8)
                    self.assertLess(sum(poly.area for poly in polygons) - coverage.area, edge**2 * 1e-8)

    def test_rejects_malformed_parent(self):
        with self.assertRaisesRegex(ValueError, "counterclockwise"):
            decompose_pentagon("p1_pentagon_a", tuple(reversed(pentagon(1))))
        with self.assertRaisesRegex(ValueError, "counterclockwise"):
            decompose_boat(tuple(reversed(boat(1))))


if __name__ == "__main__":
    unittest.main()
