import numpy as np
import pytest
import trimesh

from toothsim.interpolate import compute_tooth_transform
from toothsim.io import MatchedTeeth
from toothsim.stages import build_stage_meshes


def make_tooth(offset=(0.0, 0.0, 0.0)) -> trimesh.Trimesh:
    mesh = trimesh.creation.box(extents=[1.6, 1.1, 2.2])
    mesh.vertices += np.array(offset)
    return mesh


def moved(mesh: trimesh.Trimesh, translation) -> trimesh.Trimesh:
    out = mesh.copy()
    out.vertices += np.array(translation)
    return out


@pytest.fixture
def matched_and_transforms():
    current_a = make_tooth((0.0, 0.0, 0.0))
    target_a = moved(current_a, (1.0, 0.0, 0.0))
    current_b = make_tooth((5.0, 0.0, 0.0))
    target_b = moved(current_b, (0.0, 1.0, 0.0))
    prosthetic = make_tooth((10.0, 0.0, 0.0))

    matched = MatchedTeeth(
        pairs={"UL1": (current_a, target_a), "UL2": (current_b, target_b)},
        target_only={"UL5": prosthetic},
    )
    transforms = {
        "UL1": compute_tooth_transform(current_a, target_a, tooth_id="UL1", samples=1000),
        "UL2": compute_tooth_transform(current_b, target_b, tooth_id="UL2", samples=1000),
    }
    return matched, transforms


def test_build_stage_meshes_returns_one_mesh_per_stage(matched_and_transforms):
    matched, transforms = matched_and_transforms
    stages = build_stage_meshes(matched, transforms, n_stages=4)

    assert [s.index for s in stages] == [0, 1, 2, 3, 4]
    for stage in stages:
        assert isinstance(stage.mesh, trimesh.Trimesh)


def test_stage_zero_excludes_target_only_teeth(matched_and_transforms):
    matched, transforms = matched_and_transforms
    stages = build_stage_meshes(matched, transforms, n_stages=4)

    expected_moving_verts = sum(len(mesh.vertices) for mesh, _ in matched.pairs.values())
    assert len(stages[0].mesh.vertices) == expected_moving_verts


def test_final_stage_includes_target_only_teeth(matched_and_transforms):
    matched, transforms = matched_and_transforms
    stages = build_stage_meshes(matched, transforms, n_stages=4)

    expected_verts = sum(len(mesh.vertices) for mesh, _ in matched.pairs.values())
    expected_verts += sum(len(mesh.vertices) for mesh in matched.target_only.values())
    assert len(stages[-1].mesh.vertices) == expected_verts


def test_build_stage_meshes_raises_for_missing_transform(matched_and_transforms):
    matched, transforms = matched_and_transforms
    del transforms["UL2"]

    with pytest.raises(ValueError, match="No transform provided"):
        build_stage_meshes(matched, transforms, n_stages=4)
