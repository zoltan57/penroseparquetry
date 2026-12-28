from pathlib import Path

import pytest

from penroseparquetry.layout import build_layout
from penroseparquetry.settings import layout_spec_from_settings, load_preset, resolve_settings


ROOT = Path(__file__).resolve().parents[1]
SHIPPED_PRESETS = sorted((ROOT / "images").glob("*.cfg"))


@pytest.mark.parametrize("preset_path", SHIPPED_PRESETS[:2])
def test_shipped_presets_parse_through_settings(preset_path: Path):
    settings = load_preset(preset_path)
    spec = layout_spec_from_settings(settings)
    result = build_layout(spec)
    assert result.tiles


@pytest.mark.parametrize(
    ("preset_text", "expected"),
    [
        ("[layout]\nwidth = -100\nheight = 80\n", "positive"),
        ("[layout]\nwidth = 100\nheight = 80\nbleed = -1\n", "non-negative"),
        ("[layout]\nwidth = 100\nheight = 80\nmin_tile_edge = -5\n", "non-negative"),
    ],
)
def test_invalid_layout_values_raise_clear_validation_errors(tmp_path: Path, preset_text: str, expected: str):
    preset = tmp_path / "invalid.cfg"
    preset.write_text(preset_text, encoding="utf-8")
    settings = resolve_settings(preset)
    spec = layout_spec_from_settings(settings)
    with pytest.raises(ValueError, match=expected):
        build_layout(spec)
