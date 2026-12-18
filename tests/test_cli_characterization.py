"""Characterize the existing CLI and exported SVG structure."""

import subprocess
import sys
import sysconfig
import tempfile
import unittest
from pathlib import Path
from xml.etree import ElementTree


ROOT = Path(__file__).resolve().parents[1]
SVG = "{http://www.w3.org/2000/svg}"


class CliCharacterizationTests(unittest.TestCase):
    def test_cli_override_writes_three_parseable_svgs(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            directory = Path(temporary_directory)
            config = directory / "layout.cfg"
            config.write_text(
                "[layout]\nshape = rectangle\nwidth = 90\nheight = 100\n"
                "units = mm\ntiling_family = P3\ntile_edge = 25\nmin_tile_edge = 25\n"
                "[borders]\nborder_1 = 5:#003300\n",
                encoding="utf-8",
            )
            result = subprocess.run(
                [
                    str(Path(sysconfig.get_path("scripts")) / (
                        "penroseparquetry.exe" if sys.platform == "win32" else "penroseparquetry"
                    )),
                    "--config",
                    str(config),
                    "--width",
                    "120",
                    "--out-dir",
                    str(directory),
                    "--prefix",
                    "example",
                ],
                cwd=directory,
                capture_output=True,
                text=True,
                timeout=60,
            )

            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn("Family: P3, resolved edge: 25.000mm", result.stdout)
            expected_groups = {
                "borders_and_cnc": {"cnc_outline", "borders", "inner_trim_reference"},
                "tiles_bleed": {"veneer_tiles", "hand_trim_guide"},
                "combined_preview": {"veneer_tiles", "borders_overlay", "hand_trim_guide", "cnc_outline"},
            }
            for suffix, groups in expected_groups.items():
                with self.subTest(output=suffix):
                    root = ElementTree.parse(directory / f"example_{suffix}.svg").getroot()
                    self.assertEqual(root.tag, f"{SVG}svg")
                    self.assertTrue(groups.issubset({group.get("id") for group in root.iter(f"{SVG}g")}))
                    self.assertTrue(list(root.iter(f"{SVG}path")))
                    if suffix == "borders_and_cnc":
                        self.assertEqual(root.get("width"), "140.0000mm")

    def test_example_scripts_write_svgs_from_another_directory(self):
        examples = {
            "run_layout.py": "out",
            "run_shape_test.py": "sq16",
            "veneer-proto.py": "out",
        }
        for script, prefix in examples.items():
            with self.subTest(script=script), tempfile.TemporaryDirectory() as temporary_directory:
                directory = Path(temporary_directory)
                result = subprocess.run(
                    [sys.executable, str(ROOT / script)],
                    cwd=directory,
                    capture_output=True,
                    text=True,
                    timeout=60,
                )
                self.assertEqual(result.returncode, 0, result.stderr)
                for suffix in ("borders_and_cnc", "tiles_bleed", "combined_preview"):
                    root = ElementTree.parse(directory / f"{prefix}_{suffix}.svg").getroot()
                    self.assertEqual(root.tag, f"{SVG}svg")


if __name__ == "__main__":
    unittest.main()
