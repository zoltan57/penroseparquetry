"""Publish SVGs and presets without replacing existing files."""

import os
import re
import secrets
import string
import tempfile
from pathlib import Path
from typing import Any

from .layout import (
    LayoutResult,
    LayoutSpec,
    render_borders_svg,
    render_combined_preview_svg,
    render_tiles_bleed_svg,
)
from .settings import export_preset_text

_ID_ALPHABET = string.ascii_uppercase + string.digits
_PRESET_NAME = re.compile(r"[A-Z0-9]{8}(?:[-_ ][A-Za-z0-9][A-Za-z0-9 _.-]{0,79})?\.cfg")


def new_output_id() -> str:
    return "".join(secrets.choice(_ID_ALPHABET) for _ in range(8))


def validate_preset_filename(filename: str) -> str:
    if not _PRESET_NAME.fullmatch(filename):
        raise ValueError("Preset name must start with an eight-character ID and end in .cfg")
    return filename


def _id_in_use(folder: Path, output_id: str) -> bool:
    for path in folder.iterdir():
        name = path.name.upper()
        if name.startswith(output_id) and (
            name[8:] == ".CFG" or name[8:9] in ("-", "_", " ")
        ) and path.suffix.lower() in (".cfg", ".svg"):
            return True
    return False


def suggest_output_id(folder: Path) -> str:
    for _ in range(100):
        output_id = new_output_id()
        if not folder.exists():
            return output_id
        if not _id_in_use(folder, output_id) and not (folder / f".penrose-{output_id}.lock").exists():
            return output_id
    raise OSError("Could not find an available output ID")


def _publish(folder: Path, output_id: str, files: dict[str, str]) -> bool:
    folder.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".penrose-stage-", dir=folder) as temporary:
        stage = Path(temporary)
        for name, content in files.items():
            (stage / name).write_text(content, encoding="utf-8")
        reservation = folder / f".penrose-{output_id}.lock"
        try:
            reservation.touch(exist_ok=False)
        except FileExistsError:
            return False
        try:
            if _id_in_use(folder, output_id):
                return False
            published: list[Path] = []
            complete = False
            try:
                try:
                    for name in files:
                        destination = folder / name
                        os.link(stage / name, destination)
                        published.append(destination)
                except FileExistsError:
                    return False
                complete = True
            finally:
                if not complete:
                    for path in reversed(published):
                        path.unlink()
            return True
        finally:
            reservation.unlink()


def save_design(folder: Path, values: dict[str, Any], spec: LayoutSpec, result: LayoutResult) -> str:
    contents = {
        "borders": render_borders_svg(spec, result),
        "tiles_bleed": render_tiles_bleed_svg(spec, result),
        "combined_preview": render_combined_preview_svg(spec, result),
    }
    preset = export_preset_text(values, spec)
    for _ in range(100):
        output_id = new_output_id()
        files = {f"{output_id}_{suffix}.svg": svg for suffix, svg in contents.items()}
        files[f"{output_id}.cfg"] = preset
        if _publish(folder, output_id, files):
            return output_id
    raise OSError("Could not reserve a unique output ID")


def save_preset(folder: Path, filename: str, values: dict[str, Any], spec: LayoutSpec) -> None:
    validate_preset_filename(filename)
    if not _publish(folder, filename[:8], {filename: export_preset_text(values, spec)}):
        raise ValueError("Preset ID already exists; choose another name")
