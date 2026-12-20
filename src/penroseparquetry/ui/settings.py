"""Dashboard configuration, validation, and explicit persistence."""

import math
import os
import re
import tempfile
from pathlib import Path
from typing import Any

from ..cli import default_settings, layout_spec_from_settings, load_cfg
from ..layout import BorderBand, LayoutSpec, P3_EXTRA_COLORS
from .dashboard import DashboardState

COLOR_KEYS = {
    "thick_color": "p3_thick", "thin_color": "p3_thin",
    "sun_white_color": "p3_thick_sun_white", "sun_black_color": "p3_thick_sun_black",
    "kite_color": "p2_kite", "dart_color": "p2_dart",
    "pentagon_a_color": "pentagon_a", "pentagon_b_color": "pentagon_b",
    "pentagon_c_color": "pentagon_c", "star_color": "star",
    "boat_color": "boat", "diamond_color": "diamond",
    **{f"{key.removeprefix('p3_')}_color": key for key in P3_EXTRA_COLORS},
}


def _normalize_color(color: str) -> str:
    cleaned = color.strip().lstrip("#")
    if not re.fullmatch(r"[0-9a-fA-F]{6}", cleaned):
        raise ValueError("Colors must be six-digit hex values, such as #003366")
    return f"#{cleaned}"


def settings_from_config(path: Path | None) -> dict[str, Any]:
    values = default_settings()
    values.update(load_cfg(path))
    spec = layout_spec_from_settings(values)
    DashboardState(spec).to_layout_spec()
    return settings_from_spec(spec, values)


def settings_from_spec(spec: LayoutSpec, values: dict[str, Any]) -> dict[str, Any]:
    folder = str(values["out_dir"])
    if Path(folder).is_absolute():
        raise ValueError("Output folder must be relative to the working directory")
    return {
        "shape": spec.shape_kind, "width": spec.width, "height": spec.height,
        "units": spec.units, "bleed": spec.bleed_margin, "ngen": spec.ngen,
        "min_tile_edge": spec.min_tile_edge, "seed": spec.seed_kind,
        "rotate": spec.rotation_deg, "tiling_family": spec.tiling_family,
        "p3_sun_highlight": spec.p3_sun_highlight,
        "p3_orientation_highlight": spec.p3_orientation_highlight,
        "p3_vertex_highlight": spec.p3_vertex_highlight,
        "p3_color_priority": ",".join(spec.p3_color_priority),
        "edge_profile": spec.edge_profile or "straight",
        "parabolic_intensity": spec.parabolic_intensity,
        "parabolic_apex": spec.parabolic_apex,
        "borders": [
            {"thickness": b.thickness, "color": _normalize_color(b.color)} for b in spec.borders
        ],
        **{key: _normalize_color(spec.tile_colors[tile]) for key, tile in COLOR_KEYS.items()},
        "out_dir": folder, "prefix": values["prefix"] or "[shape][width]",
    }


def parse_settings(data: object) -> tuple[dict[str, Any], LayoutSpec]:
    if not isinstance(data, dict):
        raise ValueError("Settings must be an object")
    values = default_settings()
    try:
        for key in ("shape", "units", "seed", "tiling_family", "edge_profile", "p3_color_priority", *COLOR_KEYS):
            value = data[key]
            if not isinstance(value, str):
                raise ValueError(f"{key} must be text")
            values[key] = _normalize_color(value) if key in COLOR_KEYS else value
        for key in ("p3_sun_highlight", "p3_orientation_highlight", "p3_vertex_highlight"):
            if not isinstance(data[key], bool):
                raise ValueError(f"{key} must be true or false")
            values[key] = data[key]
        for key in ("width", "height", "bleed", "rotate", "parabolic_intensity", "parabolic_apex"):
            if isinstance(data[key], bool):
                raise ValueError(f"{key} must be a number")
            values[key] = float(data[key])
        edge = data["min_tile_edge"]
        if isinstance(edge, bool):
            raise ValueError("Minimum tile edge must be a number")
        values["min_tile_edge"] = None if edge is None else float(edge)
        ngen = data["ngen"]
        if isinstance(ngen, bool) or not isinstance(ngen, int):
            raise ValueError("Generations must be a non-negative integer")
        values["ngen"] = ngen
        borders = data["borders"]
        if not isinstance(borders, list) or len(borders) > 3:
            raise ValueError("Supports between 0 and 3 border bands")
        values["borders"] = []
        for border in borders:
            if not isinstance(border, dict) or isinstance(border.get("thickness"), bool):
                raise ValueError("Invalid border")
            color = border["color"]
            if not isinstance(color, str):
                raise ValueError("Border color must be text")
            values["borders"].append(BorderBand(float(border["thickness"]), _normalize_color(color)))
        for key in ("out_dir", "prefix"):
            if not isinstance(data[key], str):
                raise ValueError(f"{key} must be text")
            if any(character in data[key] for character in "\r\n\v\f\x1c\x1d\x1e\x85\u2028\u2029"):
                raise ValueError(f"{key} cannot contain line breaks")
            values[key] = data[key]
    except (KeyError, TypeError, OverflowError) as exc:
        raise ValueError("Missing or invalid dashboard setting") from exc
    spec = layout_spec_from_settings(values)
    DashboardState(spec).to_layout_spec()
    return values, spec


def output_directory(root: Path, folder: str) -> Path:
    path = Path(folder)
    if (not folder.strip() or re.search(r"[\x00-\x1f]", folder)
            or path.is_absolute() or ".." in path.parts or path.drive):
        raise ValueError("Output folder must be a relative folder within the working directory")
    root = root.resolve()
    result = (root / path).resolve()
    if not result.is_relative_to(root):
        raise ValueError("Output folder must be within the working directory")
    return result


def save_config(path: Path, values: dict[str, Any], spec: LayoutSpec) -> None:
    height = spec.height
    if spec.shape_kind == "circle" and (not math.isfinite(height) or height <= 0):
        height = spec.width
    sections = {
        "layout": {
            "shape": spec.shape_kind, "width": spec.width, "height": height,
            "units": spec.units, "bleed": spec.bleed_margin, "ngen": spec.ngen,
            "min_tile_edge": "" if spec.min_tile_edge is None else spec.min_tile_edge,
            "seed": spec.seed_kind, "rotate": spec.rotation_deg, "tiling_family": spec.tiling_family,
            "edge_profile": spec.edge_profile or "straight",
            "parabolic_intensity": spec.parabolic_intensity,
            "parabolic_apex": spec.parabolic_apex,
        },
        "borders": {
            f"border_{i + 1}": (
                f"{spec.borders[i].thickness}:{spec.borders[i].color}" if i < len(spec.borders) else ""
            ) for i in range(3)
        },
        "p3": {
            key: values[key] for key in (
                "thick_color", "thin_color", "sun_white_color", "sun_black_color",
                *(f"{key.removeprefix('p3_')}_color" for key in P3_EXTRA_COLORS),
            )
        } | {
            f"{rule}_highlight": values[f"p3_{rule}_highlight"]
            for rule in ("sun", "orientation", "vertex")
        } | {"color_priority": values["p3_color_priority"]},
        "p2": {key: values[key] for key in ("kite_color", "dart_color")},
        "p1": {key: values[key] for key in (
            "pentagon_a_color", "pentagon_b_color", "pentagon_c_color",
            "star_color", "boat_color", "diamond_color",
        )},
        "output": {"out_dir": values["out_dir"], "prefix": values["prefix"]},
    }
    original = path.read_text(encoding="utf-8") if path.exists() else ""
    remaining = {section: dict(options) for section, options in sections.items()}
    lines: list[str] = []
    current = ""

    def flush() -> None:
        if current in remaining:
            lines.extend(f"{key} = {value}\n" for key, value in remaining.pop(current).items())

    for line in original.splitlines(keepends=True):
        match = re.match(r"^\s*\[([^]]+)\]", line)
        if match:
            flush()
            current = match.group(1).lower()
        else:
            match = re.match(r"^(\s*)([A-Za-z_][A-Za-z_0-9]*)\s*[=:]", line)
            if match and current in remaining:
                key = match.group(2).lower()
                if key in remaining[current]:
                    lines.append(f"{match.group(1)}{key} = {remaining[current].pop(key)}\n")
                    continue
        lines.append(line if line.endswith(("\n", "\r")) else line + "\n")
    flush()
    for section, options in remaining.items():
        lines.append(f"\n[{section}]\n")
        lines.extend(f"{key} = {value}\n" for key, value in options.items())
    temporary: str | None = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w", encoding="utf-8", dir=path.parent, delete=False
        ) as file:
            temporary = file.name
            file.writelines(lines)
        if path.exists():
            os.chmod(temporary, path.stat().st_mode)
        os.replace(temporary, path)
    finally:
        if temporary is not None and os.path.exists(temporary):
            os.unlink(temporary)
