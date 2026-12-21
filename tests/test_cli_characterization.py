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
    def test_parabolic_intensity_config_and_cli_override(self):
        executable = str(Path(sysconfig.get_path("scripts")) / (
            "penroseparquetry.exe" if sys.platform == "win32" else "penroseparquetry"
        ))
        with tempfile.TemporaryDirectory() as temporary_directory:
            directory = Path(temporary_directory)
            preset = directory / "parquetry.cfg"
            preset.write_text(
                "[layout]\nedge_profile = \"parabolic\"\nparabolic_intensity = 50\n",
                encoding="utf-8",
            )
            args = [
                executable, "--shape", "rectangle", "--width", "90", "--height", "80",
                "--no-borders", "--min-edge", "25", "--ngen", "3", "--out-dir", str(directory),
                "--preset", str(preset),
            ]
            for prefix, options in (("shallow", []), ("deep", ["--parabolic-intensity", "-100"])):
                result = subprocess.run(
                    [*args, "--prefix", prefix, *options], cwd=directory,
                    capture_output=True, text=True, timeout=60,
                )
                self.assertEqual(result.returncode, 0, result.stderr)
            shallow = (directory / "shallow_profiled_parabolic_tiles_bleed.svg").read_text()
            deep = (directory / "deep_profiled_parabolic_tiles_bleed.svg").read_text()
            self.assertNotEqual(shallow, deep)
            result = subprocess.run(
                [*args, "--parabolic-intensity", "226"], cwd=directory,
                capture_output=True, text=True, timeout=60,
            )
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("between -225 and 225", result.stderr)

    def test_configured_profile_can_be_overridden_by_straight_or_legacy_option(self):
        executable = str(Path(sysconfig.get_path("scripts")) / (
            "penroseparquetry.exe" if sys.platform == "win32" else "penroseparquetry"
        ))
        with tempfile.TemporaryDirectory() as temporary_directory:
            directory = Path(temporary_directory)
            config = directory / "parquetry.cfg"
            config.write_text("[layout]\nedge_profile = \"puzzle\"\n", encoding="utf-8")
            args = [
                executable, "--shape", "rectangle", "--width", "90", "--height", "80",
                "--no-borders", "--min-edge", "25", "--ngen", "3",
                "--out-dir", str(directory), "--prefix", "example", "--preset", str(config),
            ]
            for options, suffix in (
                ([], "_profiled_puzzle"),
                (["--edge-profile", "straight"], ""),
                (["--p3-parabolic"], "_parabolic"),
            ):
                with self.subTest(options=options):
                    result = subprocess.run(
                        [*args, *options], cwd=directory, capture_output=True, text=True, timeout=60,
                    )
                    self.assertEqual(result.returncode, 0, result.stderr)
                    self.assertTrue((directory / f"example{suffix}_tiles_bleed.svg").exists())
            config.write_text("[layout]\nedge_profile = \"unknown\"\n", encoding="utf-8")
            result = subprocess.run(args, cwd=directory, capture_output=True, text=True, timeout=60)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("Edge profile must be", result.stderr)
            self.assertNotIn("Traceback", result.stderr)

    def test_shared_profiles_export_for_all_tiling_families(self):
        executable = str(Path(sysconfig.get_path("scripts")) / (
            "penroseparquetry.exe" if sys.platform == "win32" else "penroseparquetry"
        ))
        with tempfile.TemporaryDirectory() as temporary_directory:
            directory = Path(temporary_directory)
            for family in ("P1", "P2", "P3"):
                for style in ("parabolic", "spike", "puzzle", "spikes-and-arcs"):
                    with self.subTest(family=family, style=style):
                        result = subprocess.run(
                            [
                                executable, "--tiling-family", family,
                                "--shape", "rectangle", "--width", "90", "--height", "80",
                                "--no-borders", "--min-edge", "25", "--ngen", "3",
                                "--out-dir", str(directory), "--prefix", family,
                                "--edge-profile", style,
                            ],
                            cwd=directory, capture_output=True, text=True, timeout=60,
                        )
                        self.assertEqual(result.returncode, 0, result.stderr)
                        prefix = f"{family}_profiled_{style}"
                        for suffix in ("borders", "tiles_bleed", "combined_preview"):
                            root = ElementTree.parse(directory / f"{prefix}_{suffix}.svg").getroot()
                            self.assertEqual(root.tag, f"{SVG}svg")
                        tiles = ElementTree.parse(directory / f"{prefix}_tiles_bleed.svg").getroot()
                        self.assertTrue(tiles.findall(f".//{SVG}g[@id='veneer_tiles']/{SVG}path"))

    def test_p1_profile_style_exports_three_distinct_patterns(self):
        executable = str(Path(sysconfig.get_path("scripts")) / (
            "penroseparquetry.exe" if sys.platform == "win32" else "penroseparquetry"
        ))
        with tempfile.TemporaryDirectory() as temporary_directory:
            directory = Path(temporary_directory)
            args = [
                executable, "--tiling-family", "P1", "--shape", "rectangle",
                "--width", "120", "--height", "100", "--no-borders",
                "--min-edge", "25", "--ngen", "3", "--out-dir", str(directory),
                "--prefix", "example", "--p1-profiled",
            ]
            paths = {}
            for style in ("parabolic", "spike", "puzzle"):
                with self.subTest(style=style):
                    result = subprocess.run(
                        [*args, style], cwd=directory, capture_output=True, text=True, timeout=60,
                    )
                    self.assertEqual(result.returncode, 0, result.stderr)
                    suffix = "profiled" if style == "spike" else f"profiled_{style}"
                    path = directory / f"example_{suffix}_tiles_bleed.svg"
                    root = ElementTree.parse(path).getroot()
                    tile = root.find(f".//{SVG}g[@id='veneer_tiles']/{SVG}path")
                    self.assertIsNotNone(tile)
                    paths[style] = tile.get("d")
                    vx, vy, width, height = map(float, root.get("viewBox").split())
                    for tile_path in root.findall(f".//{SVG}g[@id='veneer_tiles']/{SVG}path"):
                        tokens = tile_path.get("d").split()
                        for index, token in enumerate(tokens):
                            if token in ("M", "L"):
                                x, y = float(tokens[index + 1]), -float(tokens[index + 2])
                                self.assertTrue(vx <= x <= vx + width)
                                self.assertTrue(vy <= y <= vy + height)
                    self.assertTrue((directory / f"example_{suffix}_combined_preview.svg").exists())
            self.assertEqual(len(set(paths.values())), 3)
            rejected = subprocess.run(
                [*args, "invalid"], cwd=directory, capture_output=True, text=True, timeout=60,
            )
            self.assertNotEqual(rejected.returncode, 0)
            self.assertIn("invalid choice", rejected.stderr)

    def test_p1_profiled_option_exports_separately_and_rejects_other_families(self):
        executable = str(Path(sysconfig.get_path("scripts")) / (
            "penroseparquetry.exe" if sys.platform == "win32" else "penroseparquetry"
        ))
        with tempfile.TemporaryDirectory() as temporary_directory:
            directory = Path(temporary_directory)
            args = [
                executable, "--shape", "rectangle", "--width", "120", "--height", "100",
                "--no-borders", "--min-edge", "25", "--ngen", "3",
                "--out-dir", str(directory), "--prefix", "example",
            ]
            for family in ("P2", "P3"):
                with self.subTest(family=family):
                    result = subprocess.run(
                        [*args, "--tiling-family", family, "--p1-profiled"],
                        cwd=directory, capture_output=True, text=True, timeout=60,
                    )
                    self.assertNotEqual(result.returncode, 0)
                    self.assertIn("Profiled edges are available only for P1", result.stderr)
                    self.assertFalse(list(directory.glob("*.svg")))
            for option in ([], ["--p1-profiled"]):
                result = subprocess.run(
                    [*args, "--tiling-family", "P1", *option],
                    cwd=directory, capture_output=True, text=True, timeout=60,
                )
                self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(
                (directory / "example_borders.svg").read_text(encoding="utf-8"),
                (directory / "example_profiled_borders.svg").read_text(encoding="utf-8"),
            )
            root = ElementTree.parse(directory / "example_profiled_tiles_bleed.svg").getroot()
            vx, vy, width, height = map(float, root.get("viewBox").split())
            paths = root.findall(f".//{SVG}g[@id='veneer_tiles']/{SVG}path")
            self.assertTrue(paths)
            for path in paths:
                tokens = path.get("d").split()
                self.assertGreater(tokens.count("L"), 5)
                for index, token in enumerate(tokens):
                    if token in ("M", "L"):
                        x, y = float(tokens[index + 1]), -float(tokens[index + 2])
                        self.assertTrue(vx <= x <= vx + width)
                        self.assertTrue(vy <= y <= vy + height)
            self.assertTrue((directory / "example_profiled_combined_preview.svg").exists())

    def test_p3_parabolic_option_exports_curved_tiles_and_rejects_other_families(self):
        executable = str(Path(sysconfig.get_path("scripts")) / (
            "penroseparquetry.exe" if sys.platform == "win32" else "penroseparquetry"
        ))
        with tempfile.TemporaryDirectory() as temporary_directory:
            directory = Path(temporary_directory)
            args = [
                executable, "--shape", "rectangle", "--width", "120", "--height", "100",
                "--no-borders", "--min-edge", "25", "--ngen", "3",
                "--out-dir", str(directory), "--prefix", "example",
            ]
            for family in ("P1", "P2"):
                with self.subTest(family=family):
                    rejected = subprocess.run(
                        [*args, "--tiling-family", family, "--p3-parabolic"],
                        cwd=directory, capture_output=True, text=True, timeout=60,
                    )
                    self.assertNotEqual(rejected.returncode, 0)
                    self.assertIn("Parabolic edges are available only for P3", rejected.stderr)
                    self.assertNotIn("Traceback", rejected.stderr)
                    self.assertFalse(list(directory.glob("*.svg")))
            straight = subprocess.run(
                [*args, "--tiling-family", "P3"],
                cwd=directory, capture_output=True, text=True, timeout=60,
            )
            self.assertEqual(straight.returncode, 0, straight.stderr)
            curved = subprocess.run(
                [*args, "--tiling-family", "P3", "--p3-parabolic"],
                cwd=directory, capture_output=True, text=True, timeout=60,
            )
            self.assertEqual(curved.returncode, 0, curved.stderr)
            self.assertEqual(
                (directory / "example_borders.svg").read_text(encoding="utf-8"),
                (directory / "example_parabolic_borders.svg").read_text(encoding="utf-8"),
            )
            root = ElementTree.parse(directory / "example_parabolic_tiles_bleed.svg").getroot()
            tile = root.find(f".//{SVG}g[@id='veneer_tiles']/{SVG}path")
            self.assertIsNotNone(tile)
            self.assertGreater(tile.get("d").count("L "), 4)
            vx, vy, width, height = map(float, root.get("viewBox").split())
            for path in root.findall(f".//{SVG}g[@id='veneer_tiles']/{SVG}path"):
                tokens = path.get("d").split()
                for index, token in enumerate(tokens):
                    if token in ("M", "L"):
                        x, y = float(tokens[index + 1]), -float(tokens[index + 2])
                        self.assertTrue(vx <= x <= vx + width)
                        self.assertTrue(vy <= y <= vy + height)
            self.assertTrue((directory / "example_parabolic_combined_preview.svg").exists())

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
            config = directory / "layout.cfg"
            config.write_text(
                "[layout]\nshape = \"rectangle\"\nwidth = 90\nheight = 100\n"
                "units = \"mm\"\ntiling_family = \"P3\"\nmin_tile_edge = 25\n"
                "borders = [{ thickness = 5, color = \"#003300\" }]\n"
                "[output]\nprefix = \"configured\"\n",
                encoding="utf-8",
            )
            result = subprocess.run(
                [
                    str(Path(sysconfig.get_path("scripts")) / (
                        "penroseparquetry.exe" if sys.platform == "win32" else "penroseparquetry"
                    )),
                    "--preset",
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
                "--rotate", "36", "--out-dir", str(directory), "--prefix", "p1",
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

            config = directory / "prefix.cfg"
            config.write_text("[output]\nprefix = \"configured\"\n", encoding="utf-8")
            result = subprocess.run(
                [
                    executable, "--preset", str(config), "--tiling-family", "P1",
                    "--shape", "oval", "--width", "120.1234567", "--height", "80",
                    "--no-borders", "--min-edge", "25", "--ngen", "2",
                    "--out-dir", str(directory),
                ],
                cwd=directory, capture_output=True, text=True, timeout=60,
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertTrue((directory / "configured_tiles_bleed.svg").exists())
            config.write_text("[output]\nout_dir = \"images\"\n", encoding="utf-8")
            result = subprocess.run(
                [
                    executable, "--preset", str(config), "--tiling-family", "P1",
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
            config = directory / "p2.cfg"
            config.write_text(
                "[p2]\nkite_color = \"#330066\"\ndart_color = \"#FF6600\"\n",
                encoding="utf-8",
            )
            result = subprocess.run(
                [
                    executable, "--preset", str(config), "--tiling-family", "P2", "--shape", "oval",
                    "--width", "120", "--height", "80", "--no-borders",
                    "--min-edge", "10", "--ngen", "4", "--seed", "sun",
                    "--rotate", "23", "--out-dir", str(directory),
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
            config = directory / "macros.cfg"
            config.write_text(
                "[layout]\ntiling_family = \"P1\"\nshape = \"rectangle\"\nwidth = 80\n"
                "ngen = 20\nseed = \"sun\"\nmin_tile_edge = 25\n"
                "[output]\nprefix = \"[tiling_family]x[ngen]_[shape][width]x[height]_[seed]_[units]\"\n",
                encoding="utf-8",
            )
            args = [
                executable, "--preset", str(config), "--width", "120",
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
            config = directory / "macros.cfg"
            config.write_text(
                "[layout]\ntiling_family = \"P2\"\nwidth = 100\n"
                "borders = [{ thickness = 5, color = \"#003300\" }]\n"
                "[p2]\nkite_color = \"#330066\"\n"
                "[output]\nprefix = \"[border_1]_[kite_color]_[min_tile_edge]_[bleed]\"\n",
                encoding="utf-8",
            )
            args = [executable, "--preset", str(config), "--out-dir", str(directory)]
            result = subprocess.run(args, cwd=directory, capture_output=True, text=True, timeout=60)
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

    def test_invalid_bleed_is_rejected_from_cli_and_config_without_outputs(self):
        executable = str(Path(sysconfig.get_path("scripts")) / (
            "penroseparquetry.exe" if sys.platform == "win32" else "penroseparquetry"
        ))
        with tempfile.TemporaryDirectory() as temporary_directory:
            directory = Path(temporary_directory)
            config = directory / "layout.cfg"
            for value in ("-1", "nan", "inf", "-inf"):
                for source in ("cli", "config"):
                    with self.subTest(value=value, source=source):
                        config.write_text(
                            f"[layout]\nbleed = {value if source == 'config' else 0}\n",
                            encoding="utf-8",
                        )
                        args = [executable, "--preset", str(config), "--out-dir", str(directory / "output")]
                        if source == "cli":
                            args.append(f"--bleed={value}")
                        result = subprocess.run(
                            args, cwd=directory, capture_output=True, text=True, timeout=60,
                        )
                        self.assertNotEqual(result.returncode, 0)
                        self.assertIn("Bleed must be finite and non-negative", result.stderr)
                        self.assertNotIn("Traceback", result.stderr)
                        self.assertFalse((directory / "output").exists())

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
                    [executable, "--preset", str(config)],
                    cwd=directory, capture_output=True, text=True, timeout=60,
                )
                self.assertNotEqual(result.returncode, 0)
                key = setting.splitlines()[-1].split("=", 1)[0].strip()
                self.assertIn(key, result.stderr)
                self.assertNotIn("Traceback", result.stderr)
            result = subprocess.run(
                [executable, "--tile-edge", "25"],
                cwd=directory, capture_output=True, text=True, timeout=60,
            )
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("--tile-edge", result.stderr)

if __name__ == "__main__":
    unittest.main()
