import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from penroseparquetry.colors import DEFAULT_TILE_COLORS
from penroseparquetry.config import (
    ParquetryPreset,
    default_settings,
    layout_spec_from_settings,
    load_preset,
    resolve_settings,
)


class ConfigurationTests(unittest.TestCase):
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
        self.assertEqual(settings["height"], 70)
        self.assertEqual(settings["thick_color"], "#663300")
        self.assertEqual(settings["thin_color"], "#123456")
        self.assertEqual(preset_only["width"], 90)
        self.assertEqual(preset_only["height"], None)

    def test_color_defaults_are_shared_by_settings_and_layout_spec(self):
        settings = default_settings()
        spec = layout_spec_from_settings(settings)
        self.assertEqual(spec.tile_colors, DEFAULT_TILE_COLORS)
        self.assertEqual(ParquetryPreset().p3.thick_color, DEFAULT_TILE_COLORS["p3_thick"])


if __name__ == "__main__":
    unittest.main()
