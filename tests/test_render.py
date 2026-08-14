import shutil

import pytest
import trimesh

from toothsim.render import render_stage

blender_available = pytest.mark.skipif(
    shutil.which("blender") is None, reason="blender not installed"
)


def test_render_stage_raises_clear_error_when_blender_missing(tmp_path):
    with pytest.raises(FileNotFoundError, match="not found on PATH"):
        render_stage(
            tmp_path / "stage_00.stl",
            tmp_path / "stage_00.png",
            blender_executable="definitely-not-a-real-binary-xyz",
        )


@blender_available
def test_render_stage_produces_a_real_image(tmp_path):
    mesh_path = tmp_path / "stage_00.stl"
    trimesh.creation.box(extents=[8, 8, 8]).export(mesh_path)
    output_path = tmp_path / "stage_00.png"

    render_stage(mesh_path, output_path)

    assert output_path.exists()
    # A blank/failed render is a tiny, near-empty PNG; a real framed render
    # of an 8mm cube at 1024x768 is comfortably larger than that.
    assert output_path.stat().st_size > 5_000
