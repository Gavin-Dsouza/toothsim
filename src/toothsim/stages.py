"""Combine per-tooth stage poses into one mesh per stage."""

from __future__ import annotations

from dataclasses import dataclass

import trimesh

from toothsim.interpolate import ToothTransform, apply_stage_transform, generate_stage_matrices
from toothsim.io import MatchedTeeth


@dataclass
class Stage:
    index: int
    mesh: trimesh.Trimesh


def build_stage_meshes(
    matched: MatchedTeeth,
    transforms: dict[str, ToothTransform],
    n_stages: int,
    easing: str = "ease_in_out_cubic",
) -> list[Stage]:
    """Combine every tooth's per-stage pose into one mesh per stage.

    `transforms` must have one `ToothTransform` (from
    `compute_tooth_transform`) per tooth ID in `matched.pairs`. Teeth in
    `matched.target_only` (prosthetic slots) have no current-position mesh
    to animate from, so they appear unmoved starting at the final stage
    only, rather than at every stage.
    """
    missing = set(matched.pairs) - set(transforms)
    if missing:
        raise ValueError(f"No transform provided for teeth: {sorted(missing)}")

    per_tooth_stages = {
        tooth_id: {
            stage.stage_index: stage
            for stage in generate_stage_matrices(transforms[tooth_id], n_stages, easing=easing)
        }
        for tooth_id in matched.pairs
    }

    if per_tooth_stages:
        stage_indices = sorted(next(iter(per_tooth_stages.values())))
    else:
        stage_indices = list(range(n_stages + 1))
    final_stage_index = stage_indices[-1]

    stages = []
    for stage_index in stage_indices:
        parts = [
            apply_stage_transform(matched.pairs[tooth_id][0], per_tooth_stages[tooth_id][stage_index])
            for tooth_id in matched.pairs
        ]
        if stage_index == final_stage_index:
            parts.extend(matched.target_only.values())
        combined = trimesh.util.concatenate(parts) if parts else trimesh.Trimesh()
        stages.append(Stage(index=stage_index, mesh=combined))
    return stages
