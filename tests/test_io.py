from pathlib import Path

import pytest
import trimesh

from toothsim.io import load_tooth_meshes, match_tooth_sets


def make_tooth() -> trimesh.Trimesh:
    return trimesh.creation.box(extents=[1.6, 1.1, 2.2])


def write_tooth(directory: Path, filename: str) -> None:
    make_tooth().export(directory / filename)


@pytest.fixture
def current_dir(tmp_path: Path) -> Path:
    d = tmp_path / "current"
    d.mkdir()
    return d


@pytest.fixture
def target_dir(tmp_path: Path) -> Path:
    d = tmp_path / "target"
    d.mkdir()
    return d


def test_load_tooth_meshes_keys_by_uppercased_stem(current_dir):
    write_tooth(current_dir, "ul1.stl")
    write_tooth(current_dir, "UR3.stl")

    meshes = load_tooth_meshes(current_dir)

    assert set(meshes) == {"UL1", "UR3"}
    assert isinstance(meshes["UL1"], trimesh.Trimesh)


def test_load_tooth_meshes_ignores_non_mesh_files(current_dir):
    write_tooth(current_dir, "UL1.stl")
    (current_dir / "notes.txt").write_text("not a mesh")

    meshes = load_tooth_meshes(current_dir)

    assert set(meshes) == {"UL1"}


def test_load_tooth_meshes_rejects_duplicate_ids(current_dir):
    # Same tooth ID exported twice under different extensions -- macOS's
    # case-insensitive filesystem means same-stem/different-case filenames
    # would collide on disk before this code ever runs, so use a collision
    # that's guaranteed to produce two distinct files on any filesystem.
    write_tooth(current_dir, "UL1.stl")
    write_tooth(current_dir, "UL1.ply")

    with pytest.raises(ValueError, match="Duplicate tooth id"):
        load_tooth_meshes(current_dir)


def test_match_tooth_sets_pairs_common_teeth():
    current = {"UL1": make_tooth(), "UR3": make_tooth()}
    target = {"UL1": make_tooth(), "UR3": make_tooth()}

    matched = match_tooth_sets(current, target)

    assert set(matched.pairs) == {"UL1", "UR3"}
    assert matched.target_only == {}
    assert matched.pairs["UL1"] == (current["UL1"], target["UL1"])


def test_match_tooth_sets_raises_for_tooth_missing_target():
    current = {"UL1": make_tooth()}
    target = {}

    with pytest.raises(ValueError, match="missing from target"):
        match_tooth_sets(current, target)


def test_match_tooth_sets_raises_for_undeclared_target_only_tooth():
    current = {}
    target = {"UL1": make_tooth()}

    with pytest.raises(ValueError, match="not declared in expected_target_only"):
        match_tooth_sets(current, target)


def test_match_tooth_sets_allows_declared_target_only_tooth():
    current = {}
    target = {"UL1": make_tooth()}

    matched = match_tooth_sets(current, target, expected_target_only=["ul1"])

    assert matched.pairs == {}
    assert set(matched.target_only) == {"UL1"}


def test_match_tooth_sets_raises_when_expected_target_only_not_in_target():
    current = {}
    target = {}

    with pytest.raises(ValueError, match="not found in target set"):
        match_tooth_sets(current, target, expected_target_only=["UL1"])
