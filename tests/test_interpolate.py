import numpy as np
import pytest
import trimesh
from scipy.spatial.transform import Rotation

from toothsim.easing import EASING_FUNCS, apply_easing
from toothsim.interpolate import (
    apply_stage_transform,
    compute_tooth_transform,
    generate_stage_matrices,
)


def make_tooth() -> trimesh.Trimesh:
    # A stand-in for a tooth crown: unequal extents on every axis so ICP has
    # unambiguous edges/corners to lock onto. A near-axisymmetric shape
    # (e.g. a stretched sphere) leaves rotation about that axis almost
    # unconstrained by surface fitting and makes this test flaky by
    # construction, not by bug.
    mesh = trimesh.creation.box(extents=[1.6, 1.1, 2.2])
    mesh.vertices += np.array([3.0, -1.0, 0.5])  # off-origin, like a real jaw scan
    return mesh


@pytest.fixture
def current_mesh():
    return make_tooth()


@pytest.fixture
def known_transform():
    rotation = Rotation.from_euler("xyz", [4, -6, 10], degrees=True)
    translation = np.array([0.8, -0.3, 1.2])  # mm-scale orthodontic movement
    matrix = np.eye(4)
    matrix[:3, :3] = rotation.as_matrix()
    matrix[:3, 3] = translation
    return matrix


@pytest.fixture
def target_mesh(current_mesh, known_transform):
    mesh = current_mesh.copy()
    mesh.apply_transform(known_transform)
    return mesh


def test_compute_tooth_transform_recovers_known_pose(current_mesh, target_mesh, known_transform):
    result = compute_tooth_transform(current_mesh, target_mesh, tooth_id="UL1", samples=3000)

    # ICP is applied about an arbitrary pivot, so compare the effect of the
    # fitted matrix on the mesh's own vertices rather than raw matrix entries.
    predicted = trimesh.transform_points(current_mesh.vertices, result.matrix)
    expected = trimesh.transform_points(current_mesh.vertices, known_transform)
    assert np.allclose(predicted, expected, atol=1e-2)
    assert result.fit_cost < 1e-4


def test_stage_zero_is_identity(current_mesh, target_mesh):
    result = compute_tooth_transform(current_mesh, target_mesh, tooth_id="UL1", samples=1500)
    stages = generate_stage_matrices(result, n_stages=10)

    assert stages[0].stage_index == 0
    assert stages[0].t_raw == 0.0
    assert np.allclose(stages[0].matrix, np.eye(4), atol=1e-8)

    unmoved = apply_stage_transform(current_mesh, stages[0])
    assert np.allclose(unmoved.vertices, current_mesh.vertices, atol=1e-8)


def test_final_stage_matches_target(current_mesh, target_mesh):
    result = compute_tooth_transform(current_mesh, target_mesh, tooth_id="UL1", samples=3000)
    stages = generate_stage_matrices(result, n_stages=10)

    final = stages[-1]
    assert final.stage_index == 10
    assert final.t_raw == pytest.approx(1.0)

    moved = apply_stage_transform(current_mesh, final)
    assert np.allclose(moved.vertices, target_mesh.vertices, atol=1e-2)


def test_stage_count_and_ordering(current_mesh, target_mesh):
    result = compute_tooth_transform(current_mesh, target_mesh, tooth_id="UL1", samples=1000)

    with_zero = generate_stage_matrices(result, n_stages=5, include_stage_zero=True)
    assert [s.stage_index for s in with_zero] == [0, 1, 2, 3, 4, 5]

    without_zero = generate_stage_matrices(result, n_stages=5, include_stage_zero=False)
    assert [s.stage_index for s in without_zero] == [1, 2, 3, 4, 5]

    # t_raw fractions strictly increase
    fractions = [s.t_raw for s in with_zero]
    assert fractions == sorted(fractions)
    assert fractions[0] == 0.0
    assert fractions[-1] == 1.0


def test_generate_stage_matrices_rejects_zero_stages(current_mesh, target_mesh):
    result = compute_tooth_transform(current_mesh, target_mesh, tooth_id="UL1", samples=500)
    with pytest.raises(ValueError):
        generate_stage_matrices(result, n_stages=0)


def test_easing_endpoints_are_fixed():
    for name in EASING_FUNCS:
        assert apply_easing(0.0, name) == pytest.approx(0.0, abs=1e-9)
        assert apply_easing(1.0, name) == pytest.approx(1.0, abs=1e-9)


def test_easing_is_monotonic_and_bounded():
    ts = np.linspace(0, 1, 50)
    for name in EASING_FUNCS:
        values = [apply_easing(t, name) for t in ts]
        assert all(0.0 - 1e-9 <= v <= 1.0 + 1e-9 for v in values)
        assert all(b >= a - 1e-9 for a, b in zip(values, values[1:]))


def test_easing_rejects_out_of_range():
    with pytest.raises(ValueError):
        apply_easing(1.5, "linear")


def test_easing_rejects_unknown_curve():
    with pytest.raises(ValueError):
        apply_easing(0.5, "bounce")


def test_intermediate_stage_progress_is_less_than_full(current_mesh, target_mesh):
    """A mid-treatment stage should be strictly between current and target, not overshoot."""
    result = compute_tooth_transform(current_mesh, target_mesh, tooth_id="UL1", samples=2000)
    stages = generate_stage_matrices(result, n_stages=4, easing="linear")

    mid = stages[2]  # halfway
    assert mid.t_raw == pytest.approx(0.5)
    moved = apply_stage_transform(current_mesh, mid)

    dist_to_current = np.linalg.norm(moved.vertices - current_mesh.vertices, axis=1).mean()
    dist_to_target = np.linalg.norm(moved.vertices - target_mesh.vertices, axis=1).mean()
    full_dist = np.linalg.norm(target_mesh.vertices - current_mesh.vertices, axis=1).mean()

    assert dist_to_current < full_dist
    assert dist_to_target < full_dist
