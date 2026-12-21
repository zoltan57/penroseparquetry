"""Normalized, complementary profiles for marked tile edges.

profiled_edge requires non-null start, end, label, profile_kind,
parabolic_intensity, and parabolic_apex arguments, even for non-parabolic
profiles. Callers provide resolved values.
"""

import math
from typing import Literal

from . import config as defaults

ProfileKind = Literal["parabolic", "spike", "puzzle", "spikes-and-arcs"]
PROFILE_KINDS = defaults.PROFILE_KINDS

# Profile depths are fractions of the tile edge; arcs use this segment count.
_PROFILE_DEPTHS = {"0": 0.035, "1": 0.055, "2": 0.075}
_ARC_SEGMENTS = 16
_PUZZLE_PROFILE = (
    (0.0, 0.0), (0.3125, 0.0), (0.4375, 0.25), (0.375, 0.5),
    (0.375, 0.75), (0.4375, 1.0), (0.5625, 1.0), (0.625, 0.75),
    (0.625, 0.5), (0.5625, 0.25), (0.6875, 0.0), (1.0, 0.0),
)


def validate_parabolic_intensity(intensity: float) -> None:
    if not math.isfinite(intensity) or not defaults.MIN_PARABOLIC_INTENSITY <= intensity <= defaults.MAX_PARABOLIC_INTENSITY:
        raise ValueError(
            f"Parabolic intensity must be between {defaults.MIN_PARABOLIC_INTENSITY:g} "
            f"and {defaults.MAX_PARABOLIC_INTENSITY:g} percent"
        )


def validate_parabolic_apex(apex: float) -> None:
    if not math.isfinite(apex) or not defaults.MIN_PARABOLIC_APEX <= apex <= defaults.MAX_PARABOLIC_APEX:
        raise ValueError(
            f"Parabolic apex position must be between {defaults.MIN_PARABOLIC_APEX:g} "
            f"and {defaults.MAX_PARABOLIC_APEX:g} percent"
        )


def profiled_edge(
    start: complex, end: complex, label: str, profile_kind: ProfileKind,
    parabolic_intensity: float, parabolic_apex: float,
) -> tuple[complex, ...]:
    if any(value is None for value in (
        start, end, label, profile_kind, parabolic_intensity, parabolic_apex
    )):
        raise ValueError("profiled_edge arguments cannot be None")
    depth = _PROFILE_DEPTHS[label[1:]]
    direction = -1 if label[0] == "+" else 1
    if profile_kind == "spike" or (profile_kind == "spikes-and-arcs" and label[1:] != "0"):
        profile = ((0.0, 0.0), (0.25, 0.0), (0.25, 1.0), (0.4, 0.0), (1.0, 0.0))
    elif profile_kind == "spikes-and-arcs":
        profile = (
            (0.0, 0.0),
            *((0.325 - depth * math.cos(math.pi * i / _ARC_SEGMENTS),
               math.sin(math.pi * i / _ARC_SEGMENTS)) for i in range(_ARC_SEGMENTS + 1)),
            (1.0, 0.0),
        )
    elif profile_kind == "parabolic":
        validate_parabolic_intensity(parabolic_intensity)
        validate_parabolic_apex(parabolic_apex)
        if parabolic_intensity == 0:
            return (start, end)
        depth *= parabolic_intensity / 100
        control = 2 * parabolic_apex / 100 - 0.5
        profile = tuple(
            (t * t + 2 * control * t * (1 - t), 4 * t * (1 - t))
            for t in (i / defaults.PARABOLIC_SEGMENTS for i in range(defaults.PARABOLIC_SEGMENTS + 1))
        )
        # Opposite class directions prevent crossings at narrow P3 corners.
        if label[1:] == "1":
            profile = tuple((1 - position, height) for position, height in reversed(profile))
    elif profile_kind == "puzzle":
        profile = _PUZZLE_PROFILE
    else:
        raise ValueError(f"Unknown edge profile: {profile_kind}")
    if label[0] == "-":
        profile = tuple((1 - position, height) for position, height in reversed(profile))
    edge = end - start
    return tuple(
        start + edge * (position + direction * 1j * depth * height)
        for position, height in profile
    )
