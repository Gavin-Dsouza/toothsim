import numpy as np
import pytest
import trimesh

from toothsim.scan import split_jaw_shell


def arch_box(z_offset: float) -> trimesh.Trimesh:
    mesh = trimesh.creation.box(extents=[40, 50, 8])
    mesh.vertices += np.array([0.0, 0.0, z_offset])
    return mesh


def test_split_jaw_shell_labels_by_max_z():
    upper_source = arch_box(z_offset=20.0)  # z in [16, 24]
    lower_source = arch_box(z_offset=-10.0)  # z in [-14, -6]
    combined = trimesh.util.concatenate([lower_source, upper_source])

    result = split_jaw_shell(combined)

    assert result.upper.bounds[1, 2] == pytest.approx(24.0)
    assert result.lower.bounds[1, 2] == pytest.approx(-6.0)


def test_split_jaw_shell_rejects_single_component():
    single = arch_box(z_offset=0.0)

    with pytest.raises(ValueError, match="Expected exactly 2"):
        split_jaw_shell(single)


def test_split_jaw_shell_rejects_more_than_two_components():
    combined = trimesh.util.concatenate(
        [arch_box(0.0), arch_box(20.0), arch_box(-20.0)]
    )

    with pytest.raises(ValueError, match="got 3"):
        split_jaw_shell(combined)
