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
                "units = mm\ntiling_family = P3\nmin_tile_edge = 25\n"
                "[borders]\nborder_1 = 5:#003300\n[output]\nprefix = configured\n",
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
                "--min-edge", "25", "--ngen", "4", "--seed", "sun",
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
                [*args, "--width", "100000", "--height", "100000", "--ngen", "20", "--prefix", "too_large"],
                cwd=directory, capture_output=True, text=True, timeout=60,
            )
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("P1 requested generations require more than 20000 tiles", result.stderr)
            self.assertNotIn("Traceback", result.stderr)
            self.assertFalse((directory / "too_large_tiles_bleed.svg").exists())

    def test_default_filename_and_oval_dimensions(self):
        executable = str(Path(sysconfig.get_path("scripts")) / (
            "penroseparquetry.exe" if sys.platform == "win32" else "penroseparquetry"
        ))
        with tempfile.TemporaryDirectory() as temporary_directory:
            directory = Path(temporary_directory)
            result = subprocess.run(
                [
                    executable, "--tiling-family", "P1", "--shape", "oval",
                    "--width", "120", "--height", "80", "--no-borders", "--bleed", "0",
                    "--min-edge", "25", "--ngen", "2", "--out-dir", str(directory),
                ],
                cwd=directory, capture_output=True, text=True, timeout=60,
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            path = directory / "oval120_borders_and_cnc.svg"
            root = ElementTree.parse(path).getroot()
            self.assertEqual(root.get("width"), "140.0000mm")
            self.assertEqual(root.get("height"), "100.0000mm")
            self.assertTrue((directory / "oval120_tiles_bleed.svg").exists())

            config = directory / "prefix.cfg"
            config.write_text("[output]\nprefix = configured\n", encoding="utf-8")
            result = subprocess.run(
                [
                    executable, "--config", str(config), "--tiling-family", "P1",
                    "--shape", "oval", "--width", "120.1234567", "--height", "80",
                    "--no-borders", "--min-edge", "25", "--ngen", "2",
                    "--out-dir", str(directory),
                ],
                cwd=directory, capture_output=True, text=True, timeout=60,
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertTrue((directory / "configured_tiles_bleed.svg").exists())
            config.write_text("[output]\nprefix =\n", encoding="utf-8")
            result = subprocess.run(
                [
                    executable, "--config", str(config), "--tiling-family", "P1",
                    "--shape", "oval", "--width", "120.1234567", "--height", "80",
                    "--no-borders", "--min-edge", "25", "--ngen", "2",
                    "--out-dir", str(directory),
                ],
                cwd=directory, capture_output=True, text=True, timeout=60,
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertTrue((directory / "oval120.1234567_tiles_bleed.svg").exists())

    def test_p2_cli_exports_kites_and_darts(self):
        executable = str(Path(sysconfig.get_path("scripts")) / (
            "penroseparquetry.exe" if sys.platform == "win32" else "penroseparquetry"
        ))
        with tempfile.TemporaryDirectory() as temporary_directory:
            directory = Path(temporary_directory)
            config = directory / "p2.cfg"
            config.write_text(
                "[p2]\nkite_color = #330066\ndart_color = #FF6600\n",
                encoding="utf-8",
            )
            result = subprocess.run(
                [
                    executable, "--config", str(config), "--tiling-family", "P2", "--shape", "oval",
                    "--width", "120", "--height", "80", "--no-borders",
                    "--min-edge", "10", "--ngen", "4", "--seed", "sun",
                    "--rotate", "23", "--out-dir", str(directory),
                ],
                cwd=directory, capture_output=True, text=True, timeout=60,
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn("Family: P2", result.stdout)
            root = ElementTree.parse(directory / "oval120_tiles_bleed.svg").getroot()
            colors = {path.get("fill") for path in root.iter(f"{SVG}path")}
            self.assertTrue({"#330066", "#FF6600"}.issubset(colors))
            for suffix in ("borders_and_cnc", "combined_preview"):
                root = ElementTree.parse(directory / f"oval120_{suffix}.svg").getroot()
                self.assertEqual(root.tag, f"{SVG}svg")

    def test_removed_sizing_config_is_not_silently_ignored(self):
        executable = str(Path(sysconfig.get_path("scripts")) / (
            "penroseparquetry.exe" if sys.platform == "win32" else "penroseparquetry"
        ))
        with tempfile.TemporaryDirectory() as temporary_directory:
            directory = Path(temporary_directory)
            for setting in (
                "[layout]\ntile_edge = 25",
                "[layout]\nscale_with_shape = true",
                "[layout]\nshape_edge_divisor = 20",
                "[p1]\nsegment_length = 25",
            ):
                config = directory / "old.cfg"
                config.write_text(f"{setting}\n", encoding="utf-8")
                result = subprocess.run(
                    [executable, "--config", str(config)],
                    cwd=directory, capture_output=True, text=True, timeout=60,
                )
                self.assertNotEqual(result.returncode, 0)
                self.assertIn("min_tile_edge", result.stderr)
                self.assertNotIn("Traceback", result.stderr)
            result = subprocess.run(
                [executable, "--tile-edge", "25"],
                cwd=directory, capture_output=True, text=True, timeout=60,
            )
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("--tile-edge", result.stderr)

if __name__ == "__main__":
    unittest.main()
