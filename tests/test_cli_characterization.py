"""Characterize the existing CLI and exported SVG structure."""

import subprocess
import sys
import sysconfig
import tempfile
import unittest
from pathlib import Path
from xml.etree import ElementTree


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

    def test_p1_cli_writes_svgs_and_reports_coverage_limits(self):
        executable = str(Path(sysconfig.get_path("scripts")) / (
            "penroseparquetry.exe" if sys.platform == "win32" else "penroseparquetry"
        ))
        with tempfile.TemporaryDirectory() as temporary_directory:
            directory = Path(temporary_directory)
            args = [
                executable, "--tiling-family", "P1", "--shape", "rectangle",
                "--width", "120", "--height", "100", "--no-borders",
                "--tile-edge", "25", "--min-edge", "25", "--seed", "sun",
                "--rotate", "36", "--out-dir", str(directory), "--prefix", "p1",
            ]
            result = subprocess.run(args, cwd=directory, capture_output=True, text=True, timeout=60)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn("Family: P1, resolved edge: 25.000mm", result.stdout)
            for suffix in ("borders_and_cnc", "tiles_bleed", "combined_preview"):
                root = ElementTree.parse(directory / f"p1_{suffix}.svg").getroot()
                self.assertEqual(root.tag, f"{SVG}svg")
                self.assertTrue(list(root.iter(f"{SVG}path")))

            result = subprocess.run(
                [*args, "--width", "100000", "--height", "100000", "--prefix", "too_large"],
                cwd=directory, capture_output=True, text=True, timeout=60,
            )
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("P1 coverage requires more than 20000 tiles", result.stderr)
            self.assertNotIn("Traceback", result.stderr)
            self.assertFalse((directory / "too_large_tiles_bleed.svg").exists())

if __name__ == "__main__":
    unittest.main()
