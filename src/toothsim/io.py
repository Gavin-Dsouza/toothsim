"""Load and match per-tooth meshes between the current and target directories.

Each directory holds one mesh file per tooth, named by tooth ID (e.g.
``UL1.stl``). Matching requires every current-position tooth to have a
target, since a tooth with nowhere to go can't be staged. The reverse isn't
required: a target-only tooth is expected for prosthetic slots (a tooth
planned to appear that isn't present in the current scan), but must be
listed explicitly in ``expected_target_only`` so a genuinely unmatched tooth
still raises instead of silently being dropped from the pipeline.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path

import trimesh

MESH_SUFFIXES = {".stl", ".ply"}


@dataclass
class MatchedTeeth:
    """Current/target mesh pairs plus any declared target-only (prosthetic) teeth."""

    pairs: dict[str, tuple[trimesh.Trimesh, trimesh.Trimesh]]
    target_only: dict[str, trimesh.Trimesh]


def load_tooth_meshes(directory: Path | str) -> dict[str, trimesh.Trimesh]:
    """Load every mesh in `directory`, keyed by tooth ID (filename stem, uppercased).

    Raises on duplicate IDs (e.g. ``UL1.stl`` and ``ul1.ply`` in the same
    directory) since that's almost always an accidental double-export rather
    than two distinct teeth.
    """
    directory = Path(directory)
    meshes: dict[str, trimesh.Trimesh] = {}
    for path in sorted(directory.iterdir()):
        if path.suffix.lower() not in MESH_SUFFIXES:
            continue
        tooth_id = path.stem.upper()
        if tooth_id in meshes:
            raise ValueError(f"Duplicate tooth id {tooth_id!r} in {directory} (from {path.name})")
        meshes[tooth_id] = trimesh.load(path, force="mesh")
    return meshes


def match_tooth_sets(
    current: dict[str, trimesh.Trimesh],
    target: dict[str, trimesh.Trimesh],
    expected_target_only: Iterable[str] = (),
) -> MatchedTeeth:
    """Pair current/target meshes by tooth ID.

    `expected_target_only` declares tooth IDs that are only present in
    `target` on purpose (prosthetic slots). Any other mismatch -- a tooth
    missing its target, or an undeclared target-only tooth -- raises.
    """
    expected_target_only = {tooth_id.upper() for tooth_id in expected_target_only}
    current_ids = set(current)
    target_ids = set(target)

    current_only = current_ids - target_ids
    if current_only:
        raise ValueError(
            f"Teeth present in current but missing from target (no planned pose): "
            f"{sorted(current_only)}"
        )

    target_only_ids = target_ids - current_ids
    unexpected = target_only_ids - expected_target_only
    if unexpected:
        raise ValueError(
            f"Teeth present in target but missing from current, and not declared in "
            f"expected_target_only: {sorted(unexpected)}"
        )

    missing_expected = expected_target_only - target_only_ids
    if missing_expected:
        raise ValueError(
            f"expected_target_only ids not found in target set: {sorted(missing_expected)}"
        )

    common_ids = current_ids & target_ids
    pairs = {tooth_id: (current[tooth_id], target[tooth_id]) for tooth_id in common_ids}
    target_only = {tooth_id: target[tooth_id] for tooth_id in target_only_ids}

    return MatchedTeeth(pairs=pairs, target_only=target_only)
