import numpy as np
import pytest
import trimesh

from toothsim.synthetic_target import fit_idealized_arch, write_synthetic_target


def tooth_at(x, y, z=0.0):
    mesh = trimesh.creation.box(extents=[1.6, 1.1, 2.2])
    mesh.vertices += np.array([x, y, z])
    return mesh


@pytest.fixture
def crowded_arch():
    # Roughly arc-shaped but irregularly spaced/crowded -- like real crowding.
    xs = [0, 3, 3.5, 8, 14, 15, 20]
    ys = [y**2 * -0.05 for y in xs]  # gentle arc curvature
    order = [f"T{i}" for i in range(len(xs))]
    teeth = {tid: tooth_at(x, y, z=5.0) for tid, x, y in zip(order, xs, ys)}
    return teeth, order


def test_fit_idealized_arch_returns_one_tooth_per_input(crowded_arch):
    teeth, order = crowded_arch
    target = fit_idealized_arch(teeth, order, smoothing=1.0)

    assert set(target) == set(teeth)
    for tooth_id in order:
        assert isinstance(target[tooth_id], trimesh.Trimesh)


def test_fit_idealized_arch_respaces_more_evenly(crowded_arch):
    teeth, order = crowded_arch
    target = fit_idealized_arch(teeth, order, smoothing=1.0)

    current_centroids = np.array([teeth[tid].centroid[:2] for tid in order])
    target_centroids = np.array([target[tid].centroid[:2] for tid in order])

    current_gaps = np.linalg.norm(np.diff(current_centroids, axis=0), axis=1)
    target_gaps = np.linalg.norm(np.diff(target_centroids, axis=0), axis=1)

    # Original spacing is irregular (crowded then spread out); the fitted
    # arch should be much more uniform.
    assert current_gaps.std() > target_gaps.std()
    assert target_gaps.std() < 0.5


def test_fit_idealized_arch_preserves_z_and_rotation(crowded_arch):
    teeth, order = crowded_arch
    target = fit_idealized_arch(teeth, order, smoothing=1.0)

    for tooth_id in order:
        assert target[tooth_id].centroid[2] == pytest.approx(teeth[tooth_id].centroid[2])
        # Translation-only: vertex-to-vertex offsets should all be identical.
        offsets = target[tooth_id].vertices - teeth[tooth_id].vertices
        assert np.allclose(offsets, offsets[0])


def test_fit_idealized_arch_rejects_incomplete_order(crowded_arch):
    teeth, order = crowded_arch
    with pytest.raises(ValueError, match="exactly once"):
        fit_idealized_arch(teeth, order[:-1])


def test_fit_idealized_arch_rejects_unknown_tooth_in_order(crowded_arch):
    teeth, order = crowded_arch
    with pytest.raises(ValueError, match="not in current_teeth"):
        fit_idealized_arch(teeth, order + ["nonexistent"])


def test_write_synthetic_target_writes_one_file_per_tooth(tmp_path, crowded_arch):
    teeth, order = crowded_arch
    target = fit_idealized_arch(teeth, order, smoothing=1.0)

    out_dir = tmp_path / "synthetic_target"
    write_synthetic_target(target, out_dir)

    written = {p.stem for p in out_dir.glob("*.stl")}
    assert written == set(order)
