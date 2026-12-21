"""Explicit geometry inputs for characterization tests."""

from dataclasses import replace

from penroseparquetry import create_layout_spec
from penroseparquetry import config
from penroseparquetry.edge_profiles import ProfileKind
from penroseparquetry.edge_profiles import profiled_edge as _profiled_edge
from penroseparquetry.p1_tiling import generate_p1 as _generate_p1
from penroseparquetry.p2_tiling import generate_p2 as _generate_p2
from penroseparquetry.p3_tiling import generate_p3 as _generate_p3


def layout_spec(**overrides):
    baseline = replace(
        create_layout_spec(),
        bleed_margin=10.0,
        p3_sun_highlight=False,
        parabolic_apex=30.0,
    )
    return replace(baseline, **overrides)


def generate_p1(
    min_edge, target_radius, ngen, seed_kind=config.DEFAULT_SEED,
    rotation_deg=config.DEFAULT_ROTATION_DEGREES, *, profiled=False,
    profile_kind: ProfileKind = config.DEFAULT_P1_PROFILE_KIND,
    parabolic_intensity=config.DEFAULT_PARABOLIC_INTENSITY, parabolic_apex=30.0,
):
    return _generate_p1(
        min_edge, target_radius, ngen, seed_kind, rotation_deg,
        profiled=profiled, profile_kind=profile_kind,
        parabolic_intensity=parabolic_intensity, parabolic_apex=parabolic_apex,
    )


def generate_p2(
    min_edge, target_radius, ngen, seed_kind=config.DEFAULT_SEED,
    rotation_deg=config.DEFAULT_ROTATION_DEGREES, *, profile_kind=None,
    parabolic_intensity=config.DEFAULT_PARABOLIC_INTENSITY, parabolic_apex=30.0,
):
    return _generate_p2(
        min_edge, target_radius, ngen, seed_kind, rotation_deg, profile_kind=profile_kind,
        parabolic_intensity=parabolic_intensity, parabolic_apex=parabolic_apex,
    )


def generate_p3(
    min_edge, target_radius, ngen, seed_kind=config.DEFAULT_SEED,
    rotation_deg=config.DEFAULT_ROTATION_DEGREES, *, parabolic=False, profile_kind=None,
    parabolic_intensity=config.DEFAULT_PARABOLIC_INTENSITY, parabolic_apex=30.0,
    sun_coloring=False, orientation_coloring=False, vertex_coloring=False,
    color_priority=config.P3_COLOR_RULES,
):
    return _generate_p3(
        min_edge, target_radius, ngen, seed_kind, rotation_deg, parabolic=parabolic,
        profile_kind=profile_kind, parabolic_intensity=parabolic_intensity,
        parabolic_apex=parabolic_apex, sun_coloring=sun_coloring,
        orientation_coloring=orientation_coloring, vertex_coloring=vertex_coloring,
        color_priority=color_priority,
    )


def profiled_edge(
    start, end, label, profile_kind: ProfileKind = config.DEFAULT_P1_PROFILE_KIND,
    parabolic_intensity=config.DEFAULT_PARABOLIC_INTENSITY, parabolic_apex=30.0,
):
    return _profiled_edge(start, end, label, profile_kind, parabolic_intensity, parabolic_apex)
