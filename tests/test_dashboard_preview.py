import unittest
from xml.etree import ElementTree

from shapely.affinity import scale

from geometry_helpers import layout_spec as LayoutSpec
from penroseparquetry.layout import BorderBand, build_layout
from penroseparquetry.ui.dashboard import DashboardState
from penroseparquetry.ui.preview import PreviewService, render_preview


class DashboardStateTests(unittest.TestCase):
    def test_unit_conversion_preserves_all_physical_dimensions_and_edge(self):
        state = DashboardState(LayoutSpec(
            shape_kind="rectangle", width=254, height=127, bleed_margin=12.7,
            min_tile_edge=25.4, borders=[BorderBand(25.4, "#123456")],
        ))

        inches = state.with_units("in")
        spec = inches.to_layout_spec()
        self.assertAlmostEqual(spec.width, 10)
        self.assertAlmostEqual(spec.height, 5)
        self.assertAlmostEqual(spec.bleed_margin, 0.5)
        self.assertAlmostEqual(spec.borders[0].thickness, 1)
        self.assertAlmostEqual(spec.min_tile_edge, 1)
        self.assertEqual(spec.borders[0].color, "#123456")
        restored = inches.with_units("mm").to_layout_spec()
        self.assertAlmostEqual(restored.width, 254)
        self.assertAlmostEqual(restored.min_tile_edge, 25.4)
        self.assertEqual(state.spec.min_tile_edge, 25.4)

        original_layout = build_layout(state.to_layout_spec())
        converted_layout = build_layout(spec)
        self.assertAlmostEqual(
            original_layout.effective_tile_edge, converted_layout.effective_tile_edge * 25.4
        )
        self.assertEqual(original_layout.effective_ngen, converted_layout.effective_ngen)
        self.assertLess(
            original_layout.field.symmetric_difference(
                scale(converted_layout.field, xfact=25.4, yfact=25.4, origin=(0, 0))
            ).area,
            1e-6,
        )
        self.assertEqual(len(original_layout.tiles), len(converted_layout.tiles))
        for original_tile, converted_tile in zip(original_layout.tiles, converted_layout.tiles):
            self.assertEqual(original_tile.tile_type, converted_tile.tile_type)
            self.assertLess(
                original_tile.poly.symmetric_difference(
                    scale(converted_tile.poly, xfact=25.4, yfact=25.4, origin=(0, 0))
                ).area,
                1e-6,
            )

    def test_circle_uses_diameter_without_losing_stored_height(self):
        state = DashboardState(LayoutSpec(shape_kind="circle", width=100, height=60, min_tile_edge=25))
        spec = state.to_layout_spec()
        self.assertEqual((spec.width, spec.height), (100, 100))
        self.assertEqual(state.spec.height, 60)
        spec.tile_colors["p1_star"] = "#000000"
        self.assertNotEqual(state.spec.tile_colors["p1_star"], "#000000")

    def test_invalid_inputs_are_rejected(self):
        for overrides in (
            {"width": float("nan")}, {"height": 0}, {"bleed_margin": -1},
            {"min_tile_edge": -1}, {"ngen": -1},
            {"borders": [BorderBand(float("inf"), "#000000")]},
            {"tile_colors": {"p1_star": "not a color"}},
        ):
            with self.subTest(overrides=overrides), self.assertRaises(ValueError):
                DashboardState(LayoutSpec(
                    shape_kind="rectangle",
                    **({"width": 100, "height": 100, "min_tile_edge": 25} | overrides),
                )).to_layout_spec()


class PreviewServiceTests(unittest.TestCase):
    def setUp(self):
        self.service = PreviewService(debounce_seconds=0.3)
        self.state = DashboardState(LayoutSpec(
            shape_kind="rectangle", width=80, height=60, ngen=2, min_tile_edge=25, borders=[],
        ))

    def test_first_generate_and_debounced_edits_keep_latest_success(self):
        self.assertIsNone(self.service.edit(self.state, now=0))
        first = self.service.generate(self.state)
        first_image = render_preview(first)
        self.assertEqual(ElementTree.fromstring(first_image.svg).tag, "{http://www.w3.org/2000/svg}svg")
        self.assertTrue(self.service.succeed(first, first_image))
        self.assertIs(self.service.last_success, first_image)

        old = self.service.edit(self.state, now=1)
        self.state.spec.width = 120
        current = self.service.edit(self.state, now=1.1)
        self.state.spec.width = 500
        self.assertIsNone(self.service.start(old, now=2))
        self.assertIsNone(self.service.start(current, now=1.2))
        job = self.service.start(current, now=1.41)
        self.assertIsNotNone(job)
        image = render_preview(job)
        self.assertEqual(image.spec.width, 120)
        self.assertIs(self.service.last_success, first_image)
        self.assertTrue(self.service.succeed(job, image))
        self.assertIs(self.service.last_success, image)
        self.assertEqual(self.service.status, "idle")

    def test_stale_success_and_failure_do_not_replace_current_state(self):
        first = self.service.generate(self.state)
        image = render_preview(first)
        self.service.succeed(first, image)
        old = self.service.generate(self.state)
        request = self.service.edit(self.state, now=10)
        current = self.service.start(request, now=11)
        self.assertFalse(self.service.succeed(old, image))
        self.assertFalse(self.service.fail(old, ValueError("obsolete")))
        error = ValueError("invalid input")
        self.assertTrue(self.service.fail(current, error))
        self.assertIs(self.service.error, error)
        self.assertIs(self.service.last_success, image)
        self.assertEqual(self.service.status, "error")

    def test_invalid_edit_surfaces_error_without_discarding_image(self):
        first = self.service.generate(self.state)
        image = render_preview(first)
        self.service.succeed(first, image)
        self.state.spec.width = -1
        pending = self.service.edit(self.state, now=0)
        job = self.service.start(pending, now=1)
        self.assertIsNotNone(job)
        with self.assertRaises(ValueError) as raised:
            render_preview(job)
        self.service.fail(job, raised.exception)
        self.assertEqual(self.service.status, "error")
        self.assertIs(self.service.error, raised.exception)
        self.assertIs(self.service.last_success, image)


if __name__ == "__main__":
    unittest.main()
