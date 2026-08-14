import numpy as np
import pytest
import trimesh

from toothsim.interpolate import compute_tooth_transform
from toothsim.validate import check_collisions, check_movement_rates


def make_tooth(offset=(0.0, 0.0, 0.0)) -> trimesh.Trimesh:
    mesh = trimesh.creation.box(extents=[1.6, 1.1, 2.2])
    mesh.vertices += np.array(offset)
    return mesh


def moved(mesh: trimesh.Trimesh, translation) -> trimesh.Trimesh:
    out = mesh.copy()
    out.vertices += np.array(translation)
    return out


def test_check_movement_rates_flags_fast_tooth():
    current = make_tooth()
    target = moved(current, (5.0, 0.0, 0.0))  # 5mm move
    transform = compute_tooth_transform(current, target, tooth_id="UL1", samples=1000)

    # 5mm over 1 stage * 1 week/stage = 5mm/week, way past the 0.25mm/week default.
    violations = check_movement_rates({"UL1": transform}, n_stages=1, weeks_per_stage=1.0)

    assert len(violations) == 1
    assert violations[0].tooth_id == "UL1"
    assert violations[0].mm_per_week == pytest.approx(5.0, rel=0.05)


def test_check_movement_rates_allows_slow_tooth():
    current = make_tooth()
    target = moved(current, (0.1, 0.0, 0.0))  # 0.1mm move
    transform = compute_tooth_transform(current, target, tooth_id="UL1", samples=1000)

    # 0.1mm over 10 stages * 1 week/stage = 0.01mm/week, well under the default.
    violations = check_movement_rates({"UL1": transform}, n_stages=10, weeks_per_stage=1.0)

    assert violations == []


def test_check_collisions_detects_overlap():
    pytest.importorskip("fcl")

    a = make_tooth((0.0, 0.0, 0.0))
    b = make_tooth((0.5, 0.0, 0.0))  # overlaps a (extents are 1.6 wide)
    c = make_tooth((20.0, 0.0, 0.0))  # far away

    contacts = check_collisions({"UL1": a, "UL2": b, "UL3": c})

    pairs = {frozenset((c.tooth_a, c.tooth_b)) for c in contacts}
    assert frozenset(("UL1", "UL2")) in pairs
    assert not any("UL3" in p for p in pairs)


def test_check_collisions_raises_clear_error_without_fcl(monkeypatch):
    import builtins

    real_import = builtins.__import__

    def fake_import(name, *args, **kwargs):
        if name == "fcl":
            raise ImportError("no fcl")
        return real_import(name, *args, **kwargs)

    monkeypatch.setattr(builtins, "__import__", fake_import)

    with pytest.raises(RuntimeError, match="python-fcl"):
        check_collisions({"UL1": make_tooth()})
