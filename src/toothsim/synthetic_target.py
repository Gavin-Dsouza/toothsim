"""Generate a SYNTHETIC, non-clinical target arch arrangement.

This is NOT a real orthodontic treatment plan, and it must never be used or
presented as one. It has no knowledge of your bite, jaw joints, roots, or
any clinical constraint an actual orthodontist would consider. It does
exactly one geometric thing: fits a smooth idealized curve through your
current tooth centroids (in the occlusal-view plane) and evenly respaces
each tooth's centroid along that curve, leaving rotation and gum-to-crown
height (Z) untouched. That's it -- no bite correction, no root
consideration, no clinical judgment of any kind.

Use this only to exercise the pipeline end-to-end before you have a real
target. When you get an actual ClinCheck/treatment-plan export, use that as
`data/target/` -- this writes to a separate `data/synthetic_target/`
directory specifically so the two can never get mixed up.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import trimesh
from scipy.interpolate import splev, splprep

_WARNING = (
    "WARNING: fit_idealized_arch() produces a SYNTHETIC, non-clinical target. "
    "This is not a treatment plan and reflects no clinical judgment. Do not "
    "use it, or output derived from it, for real orthodontic decisions."
)


def fit_idealized_arch(
    current_teeth: dict[str, trimesh.Trimesh],
    order: list[str],
    smoothing: float = 50.0,
) -> dict[str, trimesh.Trimesh]:
    """Return a synthetic target mesh per tooth, respaced along a smoothed arch curve.

    `order` must list every key in `current_teeth` exactly once, in physical
    order around the arch (e.g. last molar on one side through to the last
    molar on the other) -- this is how the curve fit knows which point
    follows which; get the order wrong and the fit will loop back on itself.

    `smoothing` controls how much the fitted curve is allowed to deviate
    from a perfectly smooth arc to pass near each centroid -- higher values
    smooth out more of your current arch's irregularity (crowding,
    rotation-driven offsets); 0 would pass exactly through every centroid,
    which defeats the point.
    """
    print(_WARNING)

    missing = set(order) - set(current_teeth)
    if missing:
        raise ValueError(f"order references teeth not in current_teeth: {sorted(missing)}")
    if set(order) != set(current_teeth):
        raise ValueError("order must list every tooth in current_teeth exactly once")
    if len(order) < 2:
        raise ValueError("need at least 2 teeth to fit an arch curve")

    centroids = np.array([current_teeth[tid].centroid for tid in order])
    xy = centroids[:, :2]

    degree = min(3, len(order) - 1)
    tck, _u = splprep([xy[:, 0], xy[:, 1]], s=smoothing * len(order), k=degree)

    # Evenly resample by arc length (not spline parameter t) so spacing is
    # uniform regardless of how bunched-up the original teeth were.
    fine_u = np.linspace(0, 1, 2000)
    fine_xy = np.array(splev(fine_u, tck)).T
    seg_lengths = np.linalg.norm(np.diff(fine_xy, axis=0), axis=1)
    arc_length = np.concatenate([[0.0], np.cumsum(seg_lengths)])
    target_arc = np.linspace(0, arc_length[-1], len(order))
    target_xy = np.column_stack(
        [np.interp(target_arc, arc_length, fine_xy[:, 0]), np.interp(target_arc, arc_length, fine_xy[:, 1])]
    )

    target = {}
    for i, tooth_id in enumerate(order):
        translation = np.array([target_xy[i, 0] - xy[i, 0], target_xy[i, 1] - xy[i, 1], 0.0])
        out = current_teeth[tooth_id].copy()
        out.vertices += translation
        target[tooth_id] = out
    return target


def write_synthetic_target(target: dict[str, trimesh.Trimesh], out_dir: Path | str) -> None:
    """Write synthetic target meshes to `out_dir`, which should NOT be `data/target/`."""
    print(_WARNING)
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    for tooth_id, mesh in target.items():
        mesh.export(out_dir / f"{tooth_id}.stl")
