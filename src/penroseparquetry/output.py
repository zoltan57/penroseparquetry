"""Publish SVGs and presets without replacing existing files."""

import binascii
import os
import re
import secrets
import struct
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
_OUTPUT_ID = re.compile(r"[A-Z0-9]{8}")
_PRESET_NAME = re.compile(r"[A-Z0-9]{8}(?:[-_ ][A-Za-z0-9][A-Za-z0-9 _.-]{0,79})?\.cfg")


def new_output_id() -> str:
    return "".join(secrets.choice(_ID_ALPHABET) for _ in range(8))


def validate_preset_filename(filename: str) -> str:
    if not _PRESET_NAME.fullmatch(filename):
        raise ValueError("Preset name must start with an eight-character ID and end in .cfg")
    return filename


def validate_output_id(output_id: str) -> str:
    if not _OUTPUT_ID.fullmatch(output_id):
        raise ValueError("Output ID must be exactly eight uppercase letters or digits")
    return output_id


def _id_in_use(folder: Path, output_id: str) -> bool:
    for path in folder.iterdir():
        name = path.name.upper()
        if name.startswith(output_id) and (
            name[8:] == ".CFG" or name[8:9] in ("-", "_", " ")
        ) and path.suffix.lower() in (".cfg", ".svg", ".png"):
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


def _publish(
    folder: Path,
    output_id: str,
    files: dict[str, str | bytes],
    *,
    allow_existing_id: bool = False,
) -> bool:
    folder.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".penrose-stage-", dir=folder) as temporary:
        stage = Path(temporary)
        for name, content in files.items():
            path = stage / name
            if isinstance(content, bytes):
                path.write_bytes(content)
            else:
                path.write_text(content, encoding="utf-8")
        reservation = folder / f".penrose-{output_id}.lock"
        try:
            reservation.touch(exist_ok=False)
        except FileExistsError:
            return False
        try:
            if not allow_existing_id and _id_in_use(folder, output_id):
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


def save_design(
    folder: Path,
    values: dict[str, Any],
    spec: LayoutSpec,
    result: LayoutResult,
    output_id: str | None = None,
) -> str:
    contents = {
        "borders": render_borders_svg(spec, result),
        "tiles_bleed": render_tiles_bleed_svg(spec, result),
        "combined_preview": render_combined_preview_svg(spec, result),
    }
    preset = export_preset_text(values, spec)
    requested_id = validate_output_id(output_id) if output_id is not None else None
    if requested_id is not None:
        files = {f"{requested_id}_{suffix}.svg": svg for suffix, svg in contents.items()}
        files[f"{requested_id}.cfg"] = preset
        if not _publish(folder, requested_id, files, allow_existing_id=True):
            raise ValueError("Output ID already has saved SVG or preset files")
        return requested_id

    for _ in range(100):
        generated_id = new_output_id()
        files = {f"{generated_id}_{suffix}.svg": svg for suffix, svg in contents.items()}
        files[f"{generated_id}.cfg"] = preset
        if _publish(folder, generated_id, files):
            return generated_id
    raise OSError("Could not reserve a unique output ID")


def _validate_png(data: bytes) -> None:
    if not isinstance(data, bytes) or not data.startswith(b"\x89PNG\r\n\x1a\n"):
        raise ValueError("Expected a valid PNG image")

    offset = 8
    has_header = False
    has_image_data = False
    has_end = False
    while offset < len(data):
        if offset + 12 > len(data):
            raise ValueError("Expected a valid PNG image")
        length = struct.unpack_from(">I", data, offset)[0]
        chunk_end = offset + length + 12
        if chunk_end > len(data):
            raise ValueError("Expected a valid PNG image")
        chunk_type = data[offset + 4:offset + 8]
        chunk_data = data[offset + 8:offset + 8 + length]
        checksum = struct.unpack_from(">I", data, offset + 8 + length)[0]
        if binascii.crc32(chunk_type + chunk_data) & 0xFFFFFFFF != checksum:
            raise ValueError("Expected a valid PNG image")
        if not has_header:
            if chunk_type != b"IHDR" or length != 13:
                raise ValueError("Expected a valid PNG image")
            width, height = struct.unpack_from(">II", chunk_data)
            if width == 0 or height == 0:
                raise ValueError("Expected a valid PNG image")
            has_header = True
        elif chunk_type == b"IHDR":
            raise ValueError("Expected a valid PNG image")
        if chunk_type == b"IDAT":
            has_image_data = True
        if chunk_type == b"IEND":
            if length != 0 or chunk_end != len(data):
                raise ValueError("Expected a valid PNG image")
            has_end = True
            break
        offset = chunk_end
    if not has_header or not has_image_data or not has_end:
        raise ValueError("Expected a valid PNG image")


def save_png(folder: Path, data: bytes, output_id: str | None = None) -> str:
    _validate_png(data)
    requested_id = validate_output_id(output_id) if output_id is not None else None
    if requested_id is not None:
        if not _publish(folder, requested_id, {f"{requested_id}.png": data}, allow_existing_id=True):
            raise ValueError("Output ID already has a saved PNG file")
        return requested_id
    for _ in range(100):
        output_id = new_output_id()
        if _publish(folder, output_id, {f"{output_id}.png": data}):
            return output_id
    raise OSError("Could not reserve a unique output ID")


def save_preset(folder: Path, filename: str, values: dict[str, Any], spec: LayoutSpec) -> None:
    validate_preset_filename(filename)
    if not _publish(folder, filename[:8], {filename: export_preset_text(values, spec)}, allow_existing_id=True):
        raise ValueError("Preset filename already exists; choose another name")
