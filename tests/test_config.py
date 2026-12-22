import os
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path
from unittest.mock import patch

from penroseparquetry import LayoutSpec
from penroseparquetry import config
from penroseparquetry.colors import DEFAULT_TILE_COLORS
from penroseparquetry.settings import (
    ParquetryPreset,
    default_settings,
    layout_spec_from_settings,
    load_preset,
    resolve_settings,
)


class ConfigurationTests(unittest.TestCase):
    def test_python_api_resolves_partial_design_and_colors(self):
        from penroseparquetry import create_layout_spec

        spec = create_layout_spec({
            "layout": {"width": 100, "height": 80, "edge_profile": "spike"},
            "p3": {"thick_color": "#663300"},
        })
        self.assertEqual((spec.width, spec.height, spec.edge_profile), (100, 80, "spike"))
        self.assertEqual(spec.min_tile_edge, 0)
        self.assertEqual(spec.tile_colors["p3_thick"], "#663300")
        self.assertEqual(spec.tile_colors["p3_thin"], DEFAULT_TILE_COLORS["p3_thin"])

    def test_direct_layout_requires_explicit_values(self):
        with self.assertRaises(TypeError):
            LayoutSpec(shape_kind="circle", width=100, height=100)

    def test_direct_generators_require_explicit_options(self):
        from penroseparquetry.edge_profiles import profiled_edge
        from penroseparquetry.p1_tiling import generate_p1
        from penroseparquetry.p2_tiling import generate_p2
        from penroseparquetry.p3_tiling import generate_p3

        for generator in (generate_p1, generate_p2, generate_p3):
            with self.subTest(generator=generator.__name__), self.assertRaises(TypeError):
                generator(25, 30, 2)
        with self.assertRaises(TypeError):
            profiled_edge(0j, 1 + 0j, "+1")

    def test_explicit_nonnullable_inputs_reject_none(self):
        from penroseparquetry import BorderBand, create_layout_spec
        from penroseparquetry.edge_profiles import profiled_edge

        with self.assertRaisesRegex(ValueError, "rotation_deg"):
            replace(create_layout_spec(), rotation_deg=None)
        with self.assertRaisesRegex(ValueError, "color"):
            BorderBand(1, None)
        with self.assertRaisesRegex(ValueError, "cannot be None"):
            profiled_edge(0j, 1 + 0j, "+1", "spike", None, 30)

    def test_direct_layout_rejects_missing_colors(self):
        from penroseparquetry import build_layout, create_layout_spec

        spec = replace(create_layout_spec(), tile_colors={"p3_thick": "#003366"})
        with self.assertRaisesRegex(ValueError, "Missing P3 colors"):
            build_layout(spec)

    def test_python_api_rejects_non_mapping_overrides(self):
        from penroseparquetry import create_layout_spec

        with self.assertRaisesRegex(ValueError, "Overrides must be"):
            create_layout_spec([])

    def test_configured_borders_are_copied_for_each_settings_instance(self):
        with patch.object(config, "DEFAULT_BORDERS", ((2.0, "#003300"),)):
            first = ParquetryPreset()
            second = ParquetryPreset()

        self.assertEqual((first.layout.borders[0].thickness, first.layout.borders[0].color), (2, "#003300"))
        first.layout.borders.clear()
        self.assertEqual(len(second.layout.borders), 1)

    def test_default_border_set_has_outer_and_inner_bands(self):
        borders = ParquetryPreset().layout.borders
        self.assertEqual(
            [(border.thickness, border.color) for border in borders],
            [(25.4, config.DEFAULT_BORDER_COLOR), (6.35, config.DEFAULT_BORDER_COLOR)],
        )

    def test_preset_cli_environment_and_defaults_resolve_per_field(self):
        with tempfile.TemporaryDirectory() as temporary:
            preset = Path(temporary) / "partial.cfg"
            preset.write_text(
                '[layout]\nwidth = 90\n[p3]\nthick_color = "#663300"\n',
                encoding="utf-8",
            )
            with patch.dict(
                os.environ,
                {
                    "PARQUETRY_LAYOUT__WIDTH": "80",
                    "PARQUETRY_LAYOUT__HEIGHT": "70",
                    "PARQUETRY_P3__THIN_COLOR": "#123456",
                },
                clear=True,
            ):
                settings = resolve_settings(preset, {"layout": {"width": 120}})
                preset_only = load_preset(preset)

        self.assertEqual(settings["width"], 120)
        self.assertIsNone(settings["height"])
        self.assertEqual(settings["thick_color"], "#663300")
        self.assertEqual(settings["thin_color"], "#FFFF00")
        self.assertEqual(preset_only["width"], 90)
        self.assertEqual(preset_only["height"], None)

    def test_color_defaults_are_shared_by_settings_and_layout_spec(self):
        settings = default_settings()
        spec = layout_spec_from_settings(settings)
        self.assertEqual(spec.tile_colors, DEFAULT_TILE_COLORS)
        self.assertEqual(ParquetryPreset().p3.thick_color, DEFAULT_TILE_COLORS["p3_thick"])

    def test_old_filename_template_is_rejected(self):
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "old.cfg"
            path.write_text('[output]\nprefix = "[shape]"\n', encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "prefix"):
                load_preset(path)

    def test_preset_preserves_non_ui_profile_settings(self):
        from penroseparquetry.settings import export_preset_text

        values = resolve_settings(None, {"layout": {
            "tiling_family": "P1", "p1_profiled": True, "p1_profile_kind": "puzzle",
        }})
        spec = layout_spec_from_settings(values)
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "design.cfg"
            path.write_text(export_preset_text(values, spec), encoding="utf-8")
            restored = layout_spec_from_settings(load_preset(path))
        self.assertTrue(restored.p1_profiled)
        self.assertEqual(restored.p1_profile_kind, "puzzle")


if __name__ == "__main__":
    unittest.main()
