import re
import subprocess
import sys
import sysconfig
from pathlib import Path
from xml.etree import ElementTree

import pytest


SVG = "{http://www.w3.org/2000/svg}"
EXECUTABLE = str(
    Path(sysconfig.get_path("scripts")) / ("penroseparquetry.exe" if sys.platform == "win32" else "penroseparquetry")
)


@pytest.mark.parametrize("family", ["P1", "P2", "P3"])
def test_cli_exports_three_svg_files_per_family(tmp_path: Path, family: str):
    result = subprocess.run(
        [
            EXECUTABLE,
            "--tiling-family",
            family,
            "--shape",
            "rectangle",
            "--width",
            "120",
            "--height",
            "100",
            "--no-borders",
            "--min-edge",
            "25",
            "--ngen",
            "4",
            "--out-dir",
            str(tmp_path),
        ],
        capture_output=True,
        text=True,
        timeout=120,
    )
    assert result.returncode == 0, result.stderr
    match = re.search(r"(?m)^\s+- ([A-Z0-9]{8})_borders\.svg$", result.stdout)
    assert match, result.stdout
    output_id = match.group(1)
    expected = [f"{output_id}_{suffix}.svg" for suffix in ("borders", "tiles_bleed", "combined_preview")]
    for name in expected:
        path = tmp_path / name
        assert path.exists()
        root = ElementTree.parse(path).getroot()
        assert root.tag == f"{SVG}svg"
        assert list(root.iter(f"{SVG}path"))
