"""Convert editable dashboard settings into isolated layout requests."""

import math
from copy import deepcopy
from dataclasses import dataclass
from typing import Literal

from ..config import MAX_BORDERS
from ..edge_profiles import PROFILE_KINDS, validate_parabolic_apex, validate_parabolic_intensity
from ..layout import LayoutSpec, normalize_color, resolve_min_tile_edge, validate_bleed_margin
from ..p3_tiling import validate_color_priority


@dataclass
class DashboardState:
    spec: LayoutSpec

    def to_layout_spec(self) -> LayoutSpec:
        spec = deepcopy(self.spec)
        if spec.units not in ("mm", "in"):
            raise ValueError("Units must be mm or in")
        if spec.shape_kind not in ("circle", "oval", "rectangle"):
            raise ValueError("Unsupported shape")
        if spec.tiling_family not in ("P1", "P2", "P3"):
            raise ValueError("Unsupported tiling family")
        for rule in ("sun", "orientation", "vertex"):
            if not isinstance(getattr(spec, f"p3_{rule}_highlight"), bool):
                raise ValueError(f"P3 {rule} highlight must be true or false")
        validate_color_priority(spec.p3_color_priority)
        if spec.edge_profile is not None and spec.edge_profile not in PROFILE_KINDS:
            raise ValueError("Unsupported edge profile")
        validate_parabolic_intensity(spec.parabolic_intensity)
        validate_parabolic_apex(spec.parabolic_apex)
        if spec.seed_kind not in ("star", "sun"):
            raise ValueError("Seed must be star or sun")
        if not math.isfinite(spec.width) or spec.width <= 0:
            raise ValueError("Width must be finite and positive")
        if spec.shape_kind == "circle":
            spec.height = spec.width
        if not math.isfinite(spec.height) or spec.height <= 0:
            raise ValueError("Height must be finite and positive")
        validate_bleed_margin(spec.bleed_margin)
        if not math.isfinite(spec.rotation_deg):
            raise ValueError("Rotation must be finite")
        if not isinstance(spec.ngen, int) or spec.ngen < 0:
            raise ValueError("Generations must be a non-negative integer")
        resolve_min_tile_edge(spec)
        if len(spec.borders) > MAX_BORDERS:
            raise ValueError(f"Supports between 0 and {MAX_BORDERS} border bands")
        for border in spec.borders:
            if not math.isfinite(border.thickness) or border.thickness < 0:
                raise ValueError("Border width must be finite and non-negative")
            border.color = normalize_color(border.color)
        spec.tile_colors = {
            key: normalize_color(color) for key, color in spec.tile_colors.items()
        }
        return spec

    def with_units(self, units: Literal["mm", "in"]) -> "DashboardState":
        if units not in ("mm", "in") or self.spec.units not in ("mm", "in"):
            raise ValueError("Units must be mm or in")
        spec = deepcopy(self.spec)
        if spec.units == units:
            return DashboardState(spec)
        factor = 1 / 25.4 if units == "in" else 25.4
        spec.min_tile_edge = resolve_min_tile_edge(spec) * factor
        spec.width *= factor
        spec.height *= factor
        spec.bleed_margin *= factor
        for border in spec.borders:
            border.thickness *= factor
        spec.units = units
        return DashboardState(spec)
