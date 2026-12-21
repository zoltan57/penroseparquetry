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
    def test_p3_sun_highlight_exports_with_accent_colors(self):
        executable = str(Path(sysconfig.get_path("scripts")) / (
            "penroseparquetry.exe" if sys.platform == "win32" else "penroseparquetry"
        ))
        with tempfile.TemporaryDirectory() as temporary_directory:
            directory = Path(temporary_directory)
            result = subprocess.run(
                [
                    executable,
                    "--tiling-family", "P3",
                    "--shape", "rectangle", "--width", "160", "--height", "140",
                    "--no-borders", "--min-edge", "25", "--ngen", "4", "--seed", "star",
                    "--out-dir", str(directory), "--prefix", "example",
                    "--p3-sun-highlight",
                    "--sun-white-color", "#FFCC00",
                    "--sun-black-color", "#CC3333",
                ],
                cwd=directory, capture_output=True, text=True, timeout=60,
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            combined = (directory / "example_combined_preview.svg").read_text(encoding="utf-8")
            self.assertIn('fill="#FFCC00"', combined)
            self.assertIn('fill="#CC3333"', combined)

    def test_cli_override_writes_three_parseable_svgs(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            directory = Path(temporary_directory)
            result = subprocess.run(
                [
                    str(Path(sysconfig.get_path("scripts")) / (
                        "penroseparquetry.exe" if sys.platform == "win32" else "penroseparquetry"
                    )),
                    "--shape", "rectangle", "--width", "120", "--height", "100",
                    "--min-edge", "25", "--border", "5:#003300",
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
                "borders": {"cnc_outline", "borders", "inner_trim_reference"},
                "tiles_bleed": {"veneer_tiles", "hand_trim_guide"},
                "combined_preview": {"veneer_tiles", "borders_overlay", "cnc_outline"},
            }
            self.assertEqual(
                {path.name for path in directory.glob("*.svg")},
                {f"example_{suffix}.svg" for suffix in expected_groups},
            )
            for suffix, groups in expected_groups.items():
                with self.subTest(output=suffix):
                    root = ElementTree.parse(directory / f"example_{suffix}.svg").getroot()
                    self.assertEqual(root.tag, f"{SVG}svg")
                    self.assertTrue(groups.issubset({group.get("id") for group in root.iter(f"{SVG}g")}))
                    self.assertTrue(list(root.iter(f"{SVG}path")))
                    if suffix == "borders":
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
                "--out-dir", str(directory), "--prefix", "p1",
            ]
            result = subprocess.run(args, cwd=directory, capture_output=True, text=True, timeout=60)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn("Family: P1, resolved edge: 25.000mm", result.stdout)
            for suffix in ("borders", "tiles_bleed", "combined_preview"):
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
            path = directory / "P1_starx2_oval120x80mm_borders.svg"
            root = ElementTree.parse(path).getroot()
            self.assertEqual(root.get("width"), "140.0000mm")
            self.assertEqual(root.get("height"), "100.0000mm")
            self.assertTrue((directory / "P1_starx2_oval120x80mm_tiles_bleed.svg").exists())

            result = subprocess.run(
                [
                    executable, "--prefix", "configured", "--tiling-family", "P1",
                    "--shape", "oval", "--width", "120.1234567", "--height", "80",
                    "--no-borders", "--min-edge", "25", "--ngen", "2",
                    "--out-dir", str(directory),
                ],
                cwd=directory, capture_output=True, text=True, timeout=60,
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertTrue((directory / "configured_tiles_bleed.svg").exists())
            result = subprocess.run(
                [
                    executable, "--tiling-family", "P1",
                    "--shape", "oval", "--width", "120.1234567", "--height", "80",
                    "--no-borders", "--min-edge", "25", "--ngen", "2",
                    "--out-dir", str(directory),
                ],
                cwd=directory, capture_output=True, text=True, timeout=60,
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertTrue((directory / "P1_starx2_oval120.1234567x80mm_tiles_bleed.svg").exists())

    def test_p2_cli_exports_kites_and_darts(self):
        executable = str(Path(sysconfig.get_path("scripts")) / (
            "penroseparquetry.exe" if sys.platform == "win32" else "penroseparquetry"
        ))
        with tempfile.TemporaryDirectory() as temporary_directory:
            directory = Path(temporary_directory)
            result = subprocess.run(
                [
                    executable, "--tiling-family", "P2", "--shape", "oval",
                    "--width", "120", "--height", "80", "--no-borders",
                    "--min-edge", "10", "--ngen", "4", "--seed", "sun",
                    "--kite-color", "#330066", "--dart-color", "#FF6600", "--out-dir", str(directory),
                ],
                cwd=directory, capture_output=True, text=True, timeout=60,
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn("Family: P2", result.stdout)
            root = ElementTree.parse(directory / "P2_sunx4_oval120x80mm_tiles_bleed.svg").getroot()
            colors = {path.get("fill") for path in root.iter(f"{SVG}path")}
            self.assertTrue({"#330066", "#FF6600"}.issubset(colors))
            for suffix in ("borders", "combined_preview"):
                root = ElementTree.parse(directory / f"P2_sunx4_oval120x80mm_{suffix}.svg").getroot()
                self.assertEqual(root.tag, f"{SVG}svg")

    def test_filename_macros_use_requested_values_and_cli_overrides(self):
        executable = str(Path(sysconfig.get_path("scripts")) / (
            "penroseparquetry.exe" if sys.platform == "win32" else "penroseparquetry"
        ))
        with tempfile.TemporaryDirectory() as temporary_directory:
            directory = Path(temporary_directory)
            args = [
                executable, "--tiling-family", "P1", "--shape", "rectangle", "--width", "120",
                "--ngen", "20", "--seed", "sun", "--min-edge", "25",
                "--prefix", "[tiling_family]x[ngen]_[shape][width]x[height]_[seed]_[units]",
                "--no-borders", "--out-dir", str(directory),
            ]
            result = subprocess.run(args, cwd=directory, capture_output=True, text=True, timeout=60)
            self.assertEqual(result.returncode, 0, result.stderr)
            prefix = "P1x20_rectangle120x120_sun_mm"
            for suffix in ("borders", "tiles_bleed", "combined_preview"):
                root = ElementTree.parse(directory / f"{prefix}_{suffix}.svg").getroot()
                self.assertEqual(root.tag, f"{SVG}svg")
            self.assertIn("resolved edge: 25.000mm (minimum: 25.000mm)", result.stdout)
            self.assertIn("ngen: 3 (requested: 20)", result.stdout)

            result = subprocess.run(
                [*args, "--ngen", "0"],
                cwd=directory, capture_output=True, text=True, timeout=60,
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn("resolved edge: 143.859mm (minimum: 25.000mm)", result.stdout)
            self.assertIn("ngen: 0 (requested: 0)", result.stdout)

            result = subprocess.run(
                [*args, "--prefix", "custom_[shape]_[width]"],
                cwd=directory, capture_output=True, text=True, timeout=60,
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertTrue((directory / "custom_rectangle_120_tiles_bleed.svg").exists())
            result = subprocess.run(
                [*args, "--prefix", "[out_dir]", "--out-dir", "out.0"],
                cwd=directory, capture_output=True, text=True, timeout=60,
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertTrue((directory / "out.0" / "out.0_tiles_bleed.svg").exists())

    def test_filename_macros_support_borders_colors_and_defaults(self):
        executable = str(Path(sysconfig.get_path("scripts")) / (
            "penroseparquetry.exe" if sys.platform == "win32" else "penroseparquetry"
        ))
        with tempfile.TemporaryDirectory() as temporary_directory:
            directory = Path(temporary_directory)
            args = [
                executable, "--tiling-family", "P2", "--width", "100", "--kite-color", "#330066",
                "--prefix", "[border_1]_[kite_color]_[min_tile_edge]_[bleed]", "--out-dir", str(directory),
            ]
            result = subprocess.run(
                [*args, "--border", "5:#003300"], cwd=directory, capture_output=True, text=True, timeout=60
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertTrue((directory / "5_#003300_#330066_25.4_10_tiles_bleed.svg").exists())
            result = subprocess.run(
                [*args, "--no-borders"], cwd=directory, capture_output=True, text=True, timeout=60
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertTrue((directory / "_#330066_25.4_10_tiles_bleed.svg").exists())
            result = subprocess.run(
                [*args, "--border", "7:#663300"],
                cwd=directory, capture_output=True, text=True, timeout=60,
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertTrue((directory / "7_#663300_#330066_25.4_10_tiles_bleed.svg").exists())
            root = ElementTree.parse(
                directory / "7_#663300_#330066_25.4_10_borders.svg"
            ).getroot()
            border = root.find(f".//{SVG}path[@id='border_1']")
            self.assertIsNotNone(border)
            self.assertEqual(border.get("fill"), "#663300")

    def test_invalid_filename_templates_fail_without_writing_files(self):
        executable = str(Path(sysconfig.get_path("scripts")) / (
            "penroseparquetry.exe" if sys.platform == "win32" else "penroseparquetry"
        ))
        with tempfile.TemporaryDirectory() as temporary_directory:
            directory = Path(temporary_directory)
            for template in ("[unknown]", "[shape", "../escape", "[prefix]"):
                with self.subTest(template=template):
                    result = subprocess.run(
                        [
                            executable, "--tiling-family", "P1", "--width", "100",
                            "--no-borders", "--prefix", template, "--out-dir", str(directory / "output"),
                        ],
                        cwd=directory, capture_output=True, text=True, timeout=60,
                    )
                    self.assertNotEqual(result.returncode, 0)
                    self.assertIn("prefix", result.stderr.lower())
                    self.assertNotIn("Traceback", result.stderr)
            self.assertFalse(list(directory.rglob("*.svg")))

    def test_invalid_bleed_is_rejected_without_outputs(self):
        executable = str(Path(sysconfig.get_path("scripts")) / (
            "penroseparquetry.exe" if sys.platform == "win32" else "penroseparquetry"
        ))
        with tempfile.TemporaryDirectory() as temporary_directory:
            directory = Path(temporary_directory)
            for value in ("-1", "nan", "inf", "-inf"):
                with self.subTest(value=value):
                    result = subprocess.run(
                        [executable, f"--bleed={value}", "--out-dir", str(directory / "output")],
                        cwd=directory, capture_output=True, text=True, timeout=60,
                    )
                    self.assertNotEqual(result.returncode, 0)
                    self.assertIn("Bleed must be finite and non-negative", result.stderr)
                    self.assertNotIn("Traceback", result.stderr)
                    self.assertFalse((directory / "output").exists())

    def test_removed_options_are_rejected(self):
        executable = str(Path(sysconfig.get_path("scripts")) / (
            "penroseparquetry.exe" if sys.platform == "win32" else "penroseparquetry"
        ))
        with tempfile.TemporaryDirectory() as temporary_directory:
            directory = Path(temporary_directory)
            for flag in (
                "--preset", "--rotate", "--edge-profile", "--p1-profiled",
                "--p3-parabolic", "--parabolic-intensity", "--parabolic-apex", "--tile-edge",
            ):
                result = subprocess.run(
                    [executable, flag, "25"],
                    cwd=directory, capture_output=True, text=True, timeout=60,
                )
                self.assertNotEqual(result.returncode, 0)
                self.assertIn(flag, result.stderr)
                self.assertNotIn("Traceback", result.stderr)

if __name__ == "__main__":
    unittest.main()
