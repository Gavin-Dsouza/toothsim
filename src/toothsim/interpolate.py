"""Per-tooth rigid transforms and their interpolation across stages.

Pipeline for one tooth:

1. ``compute_tooth_transform`` registers the current-position mesh onto the
   target-position mesh with ICP, giving a single rigid transform
   ``X_target = R @ X_current + t``. That transform is re-expressed as a
   rotation about the tooth's own centroid plus a translation of that
   centroid, which is the decomposition that makes a partial transform (a
   mid-treatment stage) look like the tooth turning about itself while
   drifting, rather than swinging through the world.
2. ``generate_stage_matrices`` walks that start/end pose over N stages,
   applying an easing curve (see ``easing.py``) to the progress fraction so
   movement isn't constant-speed, and SLERPs the rotation / lerps the
   centroid independently at each eased fraction.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import trimesh
from scipy.spatial.transform import Rotation, Slerp

from toothsim.easing import DEFAULT_EASING, apply_easing


@dataclass
class ToothTransform:
    """Rigid current->target transform for a single tooth, decomposed for interpolation."""

    tooth_id: str
    matrix: np.ndarray  # (4, 4) raw ICP-fit transform: X_target = matrix @ X_current
    pivot_start: np.ndarray  # (3,) centroid of the current-position mesh
    pivot_end: np.ndarray  # (3,) that same centroid carried through `matrix`
    rotation: Rotation  # rotation-about-pivot component of `matrix`
    fit_cost: float  # mean squared point-to-surface distance from ICP, for sanity-checking
    n_samples: int

    @property
    def translation_distance_mm(self) -> float:
        return float(np.linalg.norm(self.pivot_end - self.pivot_start))

    @property
    def rotation_angle_deg(self) -> float:
        return float(np.degrees(self.rotation.magnitude()))


@dataclass
class StageTransform:
    """The interpolated pose for one tooth at one stage."""

    tooth_id: str
    stage_index: int
    t_raw: float
    t_eased: float
    matrix: np.ndarray  # (4, 4), apply to the *current*-position mesh vertices


def compute_tooth_transform(
    current_mesh: trimesh.Trimesh,
    target_mesh: trimesh.Trimesh,
    tooth_id: str,
    samples: int = 2000,
    max_iterations: int = 100,
    threshold: float = 1e-9,
    seed: int | None = 0,
) -> ToothTransform:
    """Register `current_mesh` onto `target_mesh` and decompose the result.

    Assumes both meshes already live in the same coordinate frame (e.g. both
    were segmented out of scans that share an origin) and that the tooth has
    moved a plausible orthodontic distance/angle between them — ICP is
    seeded with a pure centroid-to-centroid translation, which only holds up
    if the target pose is reasonably close to the current one. For a
    same-tooth current/target pair that's the expected case; if `fit_cost`
    comes back high, check the meshes are actually the same tooth and in a
    shared frame before trusting the result.
    """
    points, _face_index = trimesh.sample.sample_surface(current_mesh, samples, seed=seed)

    initial = np.eye(4)
    initial[:3, 3] = target_mesh.centroid - current_mesh.centroid

    matrix, _transformed, cost = trimesh.registration.icp(
        points,
        target_mesh,
        initial=initial,
        threshold=threshold,
        max_iterations=max_iterations,
    )

    pivot_start = current_mesh.centroid.copy()
    pivot_end = matrix[:3, :3] @ pivot_start + matrix[:3, 3]
    rotation = Rotation.from_matrix(matrix[:3, :3])

    return ToothTransform(
        tooth_id=tooth_id,
        matrix=matrix,
        pivot_start=pivot_start,
        pivot_end=pivot_end,
        rotation=rotation,
        fit_cost=float(cost),
        n_samples=samples,
    )


def _pose_matrix(rotation: Rotation, pivot_start: np.ndarray, pivot_now: np.ndarray) -> np.ndarray:
    """Build the 4x4 matrix for: rotate about `pivot_start`, then move the pivot to `pivot_now`."""
    m = np.eye(4)
    m[:3, :3] = rotation.as_matrix()
    m[:3, 3] = pivot_now - rotation.as_matrix() @ pivot_start
    return m


def generate_stage_matrices(
    tooth_transform: ToothTransform,
    n_stages: int,
    easing: str = DEFAULT_EASING,
    include_stage_zero: bool = True,
) -> list[StageTransform]:
    """Interpolate a tooth's pose across `n_stages`.

    Stage indices run 0..n_stages when `include_stage_zero` is True (stage 0
    is the identity / current position, stage n_stages lands exactly on
    `tooth_transform`'s target), or 1..n_stages otherwise — useful when
    stage 0 is represented implicitly by the untouched current-position mesh.
    """
    if n_stages < 1:
        raise ValueError(f"n_stages must be >= 1, got {n_stages}")

    identity_rotation = Rotation.identity()
    slerp = Slerp([0.0, 1.0], Rotation.concatenate([identity_rotation, tooth_transform.rotation]))

    start_index = 0 if include_stage_zero else 1
    stages = []
    for stage_index in range(start_index, n_stages + 1):
        t_raw = stage_index / n_stages
        t_eased = apply_easing(t_raw, easing)

        rotation_i = slerp([t_eased])[0]
        pivot_i = (1 - t_eased) * tooth_transform.pivot_start + t_eased * tooth_transform.pivot_end
        matrix_i = _pose_matrix(rotation_i, tooth_transform.pivot_start, pivot_i)

        stages.append(
            StageTransform(
                tooth_id=tooth_transform.tooth_id,
                stage_index=stage_index,
                t_raw=t_raw,
                t_eased=t_eased,
                matrix=matrix_i,
            )
        )
    return stages


def apply_stage_transform(mesh: trimesh.Trimesh, stage: StageTransform) -> trimesh.Trimesh:
    """Return a new mesh with `stage`'s transform applied (does not mutate `mesh`)."""
    out = mesh.copy()
    out.apply_transform(stage.matrix)
    return out
