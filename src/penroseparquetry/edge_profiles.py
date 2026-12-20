"""Normalized, complementary profiles for marked tile edges."""

from typing import Literal

ProfileKind = Literal["parabolic", "spike", "puzzle"]

_PROFILE_DEPTHS = {"0": 0.035, "1": 0.055, "2": 0.075}
_PUZZLE_PROFILE = (
    (0.0, 0.0), (0.3125, 0.0), (0.4375, 0.25), (0.375, 0.5),
    (0.375, 0.75), (0.4375, 1.0), (0.5625, 1.0), (0.625, 0.75),
    (0.625, 0.5), (0.5625, 0.25), (0.6875, 0.0), (1.0, 0.0),
)


def profiled_edge(
    start: complex, end: complex, label: str, profile_kind: ProfileKind = "spike"
) -> tuple[complex, ...]:
    depth = _PROFILE_DEPTHS[label[1:]]
    direction = -1 if label[0] == "+" else 1
    if profile_kind == "spike":
        profile = ((0.0, 0.0), (0.5, 1.0), (1.0, 0.0))
    elif profile_kind == "parabolic":
        profile = tuple((t, 4 * t * (1 - t)) for t in (i / 32 for i in range(33)))
    elif profile_kind == "puzzle":
        profile = _PUZZLE_PROFILE
    else:
        raise ValueError(f"Unknown edge profile: {profile_kind}")
    edge = end - start
    return tuple(
        start + edge * (position + direction * 1j * depth * height)
        for position, height in profile
    )
