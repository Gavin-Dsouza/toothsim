"""Split a combined-arch shell export into labeled upper/lower arch meshes.

An iTero/OrthoCAD "locked occlusion, both jaws" export is a single mesh file
containing two disconnected surfaces -- the upper arch and the lower arch,
each with teeth fused to gum tissue -- not a per-tooth segmentation.
Individual teeth still need to be manually segmented out of each arch in
Meshmixer/Blender (see README) before they can feed
`interpolate.compute_tooth_transform`. This module only gets you from "one
raw scan file" to "two labeled arch meshes" as a preprocessing step before
that segmentation.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import trimesh


@dataclass
class ArchPair:
    upper: trimesh.Trimesh
    lower: trimesh.Trimesh


def split_jaw_shell(mesh: trimesh.Trimesh) -> ArchPair:
    """Split a combined upper+lower shell into labeled arch meshes.

    Assumes the two arches are disconnected surfaces (true for iTero/OrthoCAD
    "locked occlusion, both jaws" exports) and labels whichever component
    reaches the higher Z as the upper arch. Verified against a real iTero
    export: the upper arch's palate reaches Z ~24mm there against the lower
    arch's max of Z ~5mm, and the two components' Z ranges barely overlap --
    a much larger gap than scanner noise, so this isn't a coin flip. Raises
    if the mesh doesn't split into exactly two components, since that means
    it isn't this kind of combined export (or needs cleanup first).
    """
    components = mesh.split(only_watertight=False)
    if len(components) != 2:
        raise ValueError(
            f"Expected exactly 2 disconnected components (upper + lower arch), "
            f"got {len(components)}. This isn't a combined both-jaws shell "
            f"export, or it needs cleanup before splitting."
        )

    lower, upper = sorted(components, key=lambda part: part.bounds[1, 2])
    return ArchPair(upper=upper, lower=lower)


def load_jaw_shell(path: Path | str) -> ArchPair:
    """Load a combined-arch STL/PLY and split it into labeled arch meshes."""
    mesh = trimesh.load(path, force="mesh")
    return split_jaw_shell(mesh)
