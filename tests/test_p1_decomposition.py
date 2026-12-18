"""Geometric checks for the P1 composition patches."""

import cmath
import math
import unittest

from shapely import set_precision
from shapely.geometry import LineString, Polygon
from shapely.ops import unary_union

from penroseparquetry.p1_decomposition import (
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
        for kind, diamonds in (("pentagon_a", 0), ("pentagon_b", 1), ("pentagon_c", 2)):
            with self.subTest(kind=kind):
                tiles = decompose_pentagon(kind, parent)
                self.assertEqual(sum(tile.tile_type == "diamond" for tile in tiles), diamonds)
                self.assertEqual(sum(tile.tile_type.startswith("pentagon") for tile in tiles), 6)
                self.assert_patch_valid(tiles)
                for tile in tiles:
                    for i, vertex in enumerate(tile.vertices):
                        self.assertAlmostEqual(abs(vertex - tile.vertices[(i + 1) % len(tile.vertices)]), 1)

    def test_adjacent_parent_patches_join_without_overlap_or_a_seam_gap(self):
        parent = pentagon(PHI**2)
        neighbor = place_on_edge(pentagon(PHI**2), 2, parent[1], parent[0])
        tiles = decompose_pentagon("pentagon_a", parent) + decompose_pentagon(
            "pentagon_b", neighbor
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
            [sum(tile.tile_type == kind for tile in star_tiles) for kind in ("star", "pentagon_c", "boat")],
            [1, 5, 5],
        )
        tiles = star_tiles + decompose_pentagon("pentagon_c", neighbor)
        self.assert_patch_valid(tiles)
        seam_points = (parent[0] * 0.8 + parent[1] * 0.2, parent[0] * 0.2 + parent[1] * 0.8)
        seam = LineString([(point.real, point.imag) for point in seam_points])
        self.assertLess(
            seam.buffer(0.1).difference(unary_union([polygon(tile) for tile in tiles])).area,
            1e-8,
        )

    def test_two_generations_preserve_matching_and_central_coverage(self):
        parent = pentagon(PHI**4)
        first = decompose_pentagon("pentagon_a", parent)
        tiles = tuple(child for tile in first for child in decompose_pentagon(tile.tile_type, tile.vertices))
        self.assert_patch_valid(tiles)
        core = Polygon([(vertex.real, vertex.imag) for vertex in parent]).buffer(-3)
        self.assertGreater(core.area, 0)
        self.assertLess(core.difference(unary_union([polygon(tile) for tile in tiles])).area, 1e-8)

    def test_boat_and_diamond_patches_join_to_pentagon_neighbors(self):
        cases = (
            (boat(PHI**2), decompose_boat, 0, "pentagon_c", 0, (1, 3, 3)),
            (boat(PHI**2), decompose_boat, 3, "pentagon_c", 2, (1, 3, 3)),
            (diamond(PHI**2), decompose_diamond, 0, "pentagon_c", 2, (1, 1, 1)),
            (diamond(PHI**2), decompose_diamond, 2, "pentagon_b", 3, (1, 1, 1)),
        )
        for parent, split, edge_index, neighbor_kind, neighbor_edge, counts in cases:
            with self.subTest(split=split.__name__, edge=edge_index):
                start = parent[edge_index]
                end = parent[(edge_index + 1) % len(parent)]
                neighbor = place_on_edge(pentagon(PHI**2), neighbor_edge, end, start)
                patch = split(parent)
                self.assertEqual(
                    tuple(sum(tile.tile_type == kind for tile in patch) for kind in ("star", "pentagon_c", "boat")),
                    counts,
                )
                tiles = patch + decompose_pentagon(neighbor_kind, neighbor)
                self.assert_patch_valid(tiles)
                seam_points = (start * 0.8 + end * 0.2, start * 0.2 + end * 0.8)
                seam = LineString([(point.real, point.imag) for point in seam_points]).buffer(0.1)
                self.assertLess(seam.difference(unary_union([polygon(tile) for tile in tiles])).area, 1e-8)

    def test_four_generations_from_star_use_all_shapes(self):
        tiles = (MarkedTile("star", star(PHI**8), ("+1",) * 10),)
        for _ in range(4):
            tiles = tuple(child for tile in tiles for child in decompose(tile))
            self.assert_patch_valid(tiles)
        self.assertEqual({tile.tile_type for tile in tiles}, {
            "pentagon_a", "pentagon_b", "pentagon_c", "star", "boat", "diamond"
        })

    def test_rejects_malformed_parent(self):
        with self.assertRaisesRegex(ValueError, "counterclockwise"):
            decompose_pentagon("pentagon_a", tuple(reversed(pentagon(1))))
        with self.assertRaisesRegex(ValueError, "counterclockwise"):
            decompose_boat(tuple(reversed(boat(1))))


if __name__ == "__main__":
    unittest.main()
