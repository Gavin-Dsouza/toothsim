"""Easing curves for shaping stage progress.

Real tooth movement is not constant-speed: it tends to accelerate once
periodontal remodeling gets going and taper off as a stage's target is
approached. All functions here map a linear progress fraction ``t`` in
``[0, 1]`` (stage_index / total_stages) to an eased fraction in the same
range, with ``f(0) == 0`` and ``f(1) == 1`` so the first stage always starts
at the current position and the last stage always lands exactly on target.
"""

from __future__ import annotations

import math


def linear(t: float) -> float:
    return t


def ease_in_out_sine(t: float) -> float:
    return -(math.cos(math.pi * t) - 1) / 2


def ease_in_out_quad(t: float) -> float:
    if t < 0.5:
        return 2 * t * t
    return 1 - ((-2 * t + 2) ** 2) / 2


def ease_in_out_cubic(t: float) -> float:
    if t < 0.5:
        return 4 * t * t * t
    return 1 - ((-2 * t + 2) ** 3) / 2


EASING_FUNCS = {
    "linear": linear,
    "ease_in_out_sine": ease_in_out_sine,
    "ease_in_out_quad": ease_in_out_quad,
    "ease_in_out_cubic": ease_in_out_cubic,
}

DEFAULT_EASING = "ease_in_out_cubic"


def apply_easing(t: float, easing: str = DEFAULT_EASING) -> float:
    if not 0.0 <= t <= 1.0:
        raise ValueError(f"t must be in [0, 1], got {t}")
    try:
        func = EASING_FUNCS[easing]
    except KeyError:
        raise ValueError(
            f"Unknown easing {easing!r}, choose from {sorted(EASING_FUNCS)}"
        ) from None
    return func(t)
