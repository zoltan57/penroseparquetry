"""Characterize the CLI and exported SVG structure."""

import re
import subprocess
import sys
import sysconfig
import tempfile
import unittest
from pathlib import Path
from xml.etree import ElementTree

from penroseparquetry.layout import build_layout, render_combined_preview_svg
from penroseparquetry.settings import layout_spec_from_settings, load_preset

SVG = "{http://www.w3.org/2000/svg}"
EXECUTABLE = str(Path(sysconfig.get_path("scripts")) / (
    "penroseparquetry.exe" if sys.platform == "win32" else "penroseparquetry"
))


class CliCharacterizationTests(unittest.TestCase):
    def run_cli(self, directory, *args):
        return subprocess.run(
            [EXECUTABLE, *args], cwd=directory, capture_output=True, text=True, timeout=60,
        )

    def output_id(self, result):
        self.assertEqual(result.returncode, 0, result.stderr)
        match = re.search(r"(?m)^\s+- ([A-Z0-9]{8})_borders\.svg$", result.stdout)
        self.assertIsNotNone(match, result.stdout)
        return match.group(1)

    def test_cli_writes_four_matching_files_and_preset_reproduces_preview(self):
        with tempfile.TemporaryDirectory() as temporary:
            directory = Path(temporary)
            result = self.run_cli(
                directory, "--shape", "rectangle", "--width", "120", "--height", "100",
                "--min-edge", "25", "--border", "5:#003300", "--out-dir", str(directory),
            )
            output_id = self.output_id(result)
            self.assertIn("Family: P3, resolved edge: 25.000mm", result.stdout)
            expected_groups = {
                "borders": {"cnc_outline", "borders", "inner_trim_reference"},
                "tiles_bleed": {"veneer_tiles", "hand_trim_guide"},
                "combined_preview": {"veneer_tiles", "borders_overlay", "cnc_outline"},
            }
            self.assertEqual(
                {path.name for path in directory.iterdir()},
                {f"{output_id}_{suffix}.svg" for suffix in expected_groups} | {f"{output_id}.cfg"},
            )
            for suffix, groups in expected_groups.items():
                with self.subTest(output=suffix):
                    root = ElementTree.parse(directory / f"{output_id}_{suffix}.svg").getroot()
                    self.assertEqual(root.tag, f"{SVG}svg")
                    self.assertTrue(groups.issubset({group.get("id") for group in root.iter(f"{SVG}g")}))
                    self.assertTrue(list(root.iter(f"{SVG}path")))
                    if suffix == "borders":
                        self.assertEqual(root.get("width"), "140.0000mm")
            spec = layout_spec_from_settings(load_preset(directory / f"{output_id}.cfg"))
            self.assertEqual(
                render_combined_preview_svg(spec, build_layout(spec)),
                (directory / f"{output_id}_combined_preview.svg").read_text(encoding="utf-8"),
            )

    def test_p3_sun_highlight_exports_with_accent_colors(self):
        with tempfile.TemporaryDirectory() as temporary:
            directory = Path(temporary)
            result = self.run_cli(
                directory, "--tiling-family", "P3", "--shape", "rectangle",
                "--width", "160", "--height", "140", "--no-borders", "--min-edge", "25",
                "--ngen", "4", "--seed", "star", "--out-dir", str(directory),
                "--p3-sun-highlight", "--sun-white-color", "#FFCC00", "--sun-black-color", "#CC3333",
            )
            output_id = self.output_id(result)
            combined = (directory / f"{output_id}_combined_preview.svg").read_text(encoding="utf-8")
            self.assertIn('fill="#FFCC00"', combined)
            self.assertIn('fill="#CC3333"', combined)

    def test_p1_cli_writes_svgs_and_reports_coverage_limits(self):
        with tempfile.TemporaryDirectory() as temporary:
            directory = Path(temporary)
            args = (
                "--tiling-family", "P1", "--shape", "rectangle", "--width", "120", "--height", "100",
                "--no-borders", "--min-edge", "25", "--ngen", "4", "--seed", "sun",
                "--out-dir", str(directory),
            )
            result = self.run_cli(directory, *args)
            output_id = self.output_id(result)
            self.assertIn("Family: P1, resolved edge: 25.000mm", result.stdout)
            for suffix in ("borders", "tiles_bleed", "combined_preview"):
                root = ElementTree.parse(directory / f"{output_id}_{suffix}.svg").getroot()
                self.assertEqual(root.tag, f"{SVG}svg")
                self.assertTrue(list(root.iter(f"{SVG}path")))
            existing = {path.name for path in directory.iterdir()}
            result = self.run_cli(directory, *args, "--width", "100000", "--height", "100000", "--ngen", "20")
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("P1 requested generations require more than 20000 tiles", result.stderr)
            self.assertNotIn("Traceback", result.stderr)
            self.assertEqual({path.name for path in directory.iterdir()}, existing)

    def test_repeated_runs_get_distinct_ids_and_keep_oval_dimensions(self):
        with tempfile.TemporaryDirectory() as temporary:
            directory = Path(temporary)
            args = (
                "--tiling-family", "P1", "--shape", "oval", "--width", "120", "--height", "80",
                "--no-borders", "--bleed", "0", "--min-edge", "25", "--ngen", "2",
                "--out-dir", str(directory),
            )
            first = self.output_id(self.run_cli(directory, *args))
            second = self.output_id(self.run_cli(directory, *args))
            self.assertNotEqual(first, second)
            self.assertEqual(len(list(directory.iterdir())), 8)
            root = ElementTree.parse(directory / f"{first}_borders.svg").getroot()
            self.assertEqual(root.get("width"), "140.0000mm")
            self.assertEqual(root.get("height"), "100.0000mm")

    def test_p2_cli_exports_kites_and_darts(self):
        with tempfile.TemporaryDirectory() as temporary:
            directory = Path(temporary)
            result = self.run_cli(
                directory, "--tiling-family", "P2", "--shape", "oval",
                "--width", "120", "--height", "80", "--no-borders", "--min-edge", "10",
                "--ngen", "4", "--seed", "sun", "--kite-color", "#330066",
                "--dart-color", "#FF6600", "--out-dir", str(directory),
            )
            output_id = self.output_id(result)
            self.assertIn("Family: P2", result.stdout)
            root = ElementTree.parse(directory / f"{output_id}_tiles_bleed.svg").getroot()
            colors = {path.get("fill") for path in root.iter(f"{SVG}path")}
            self.assertTrue({"#330066", "#FF6600"}.issubset(colors))

    def test_invalid_finite_geometry_inputs_are_rejected_without_outputs(self):
        with tempfile.TemporaryDirectory() as temporary:
            directory = Path(temporary)
            for args in (
                ("--bleed=-1",), ("--bleed=nan",), ("--bleed=inf",),
                ("--shape", "rectangle", "--width=nan"), ("--height=inf",),
                ("--border=nan:#003300",),
            ):
                with self.subTest(args=args):
                    result = self.run_cli(directory, *args, "--out-dir", str(directory / "output"))
                    self.assertNotEqual(result.returncode, 0)
                    self.assertIn("finite", result.stderr)
                    self.assertNotIn("Traceback", result.stderr)
                    self.assertFalse((directory / "output").exists())

    def test_removed_options_are_rejected(self):
        with tempfile.TemporaryDirectory() as temporary:
            directory = Path(temporary)
            for flag in (
                "--prefix", "--preset", "--rotate", "--edge-profile", "--p1-profiled",
                "--p3-parabolic", "--parabolic-intensity", "--parabolic-apex", "--tile-edge",
            ):
                with self.subTest(flag=flag):
                    result = self.run_cli(directory, flag, "25")
                    self.assertNotEqual(result.returncode, 0)
                    self.assertIn(flag, result.stderr)
                    self.assertNotIn("Traceback", result.stderr)


if __name__ == "__main__":
    unittest.main()
