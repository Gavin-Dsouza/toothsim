"""Sanity checks on staged tooth movement: rate limits and neighbor collisions."""

from __future__ import annotations

from dataclasses import dataclass

import trimesh

from toothsim.interpolate import ToothTransform


@dataclass
class RateViolation:
    tooth_id: str
    mm_per_week: float
    deg_per_week: float
    limit_mm_per_week: float
    limit_deg_per_week: float


def check_movement_rates(
    transforms: dict[str, ToothTransform],
    n_stages: int,
    weeks_per_stage: float,
    max_mm_per_week: float = 0.25,
    max_deg_per_week: float = 2.0,
) -> list[RateViolation]:
    """Flag teeth whose average per-week movement exceeds realistic orthodontic limits.

    Defaults (0.25mm/week translation, 2deg/week rotation) are commonly cited
    safe per-tray limits for orthodontic tooth movement -- treat them as a
    sanity check on your staging (e.g. too few stages for a big repositioning),
    not a clinical guarantee. This checks the average rate over the whole
    treatment; it won't catch a single stage that's fast if others are slow,
    since easing intentionally makes per-stage speed uneven.
    """
    total_weeks = n_stages * weeks_per_stage
    violations = []
    for tooth_id, transform in transforms.items():
        mm_per_week = transform.translation_distance_mm / total_weeks
        deg_per_week = transform.rotation_angle_deg / total_weeks
        if mm_per_week > max_mm_per_week or deg_per_week > max_deg_per_week:
            violations.append(
                RateViolation(
                    tooth_id=tooth_id,
                    mm_per_week=mm_per_week,
                    deg_per_week=deg_per_week,
                    limit_mm_per_week=max_mm_per_week,
                    limit_deg_per_week=max_deg_per_week,
                )
            )
    return violations


@dataclass
class Collision:
    tooth_a: str
    tooth_b: str


def check_collisions(stage_meshes: dict[str, trimesh.Trimesh]) -> list[Collision]:
    """Pairwise collision check between teeth at a single stage.

    Requires the optional `collision` extra (`pip install -e ".[collision]"`,
    which pulls in python-fcl) -- trimesh's CollisionManager needs it for
    mesh-mesh queries and raises a clear error here if it's missing.
    """
    try:
        import fcl  # noqa: F401
    except ImportError as exc:
        raise RuntimeError(
            "Collision checking requires python-fcl. Install the 'collision' extra: "
            "pip install -e '.[collision]'"
        ) from exc

    manager = trimesh.collision.CollisionManager()
    for tooth_id, mesh in stage_meshes.items():
        manager.add_object(tooth_id, mesh)
    _is_collision, contacts = manager.in_collision_internal(return_names=True)
    return [Collision(tooth_a=a, tooth_b=b) for a, b in contacts]
