"""Load a raw combined-arch scan export and report what's actually in it.

Usage:
    python scripts/inspect_scan.py /path/to/export.stl [--out-dir data/current]

Splits the file into upper/lower arch meshes (see toothsim.scan) and prints
basic stats. Pass --out-dir to also write the split arches out as
`arch_upper.stl` / `arch_lower.stl` there, e.g. into data/current/ as a
starting point for manual per-tooth segmentation (see README) -- this script
does not segment individual teeth itself.
"""

from __future__ import annotations

import argparse
from pathlib import Path

import trimesh

from toothsim.scan import load_jaw_shell


def describe(name: str, mesh: trimesh.Trimesh) -> None:
    print(f"{name}:")
    print(f"  vertices:   {len(mesh.vertices):,}")
    print(f"  faces:      {len(mesh.faces):,}")
    print(f"  watertight: {mesh.is_watertight}")
    b = mesh.bounds
    print(f"  bounds:     x[{b[0][0]:.1f}, {b[1][0]:.1f}]  y[{b[0][1]:.1f}, {b[1][1]:.1f}]  z[{b[0][2]:.1f}, {b[1][2]:.1f}]")
    print(f"  extents mm: {mesh.extents.round(1).tolist()}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("scan_path", type=Path, help="Path to the combined-arch STL/PLY export")
    parser.add_argument("--out-dir", type=Path, default=None, help="Directory to write split arch meshes into")
    args = parser.parse_args()

    if not args.scan_path.exists():
        raise SystemExit(f"No such file: {args.scan_path}")

    print(f"Loading {args.scan_path} ...")
    arches = load_jaw_shell(args.scan_path)

    describe("Upper arch", arches.upper)
    describe("Lower arch", arches.lower)

    print()
    print("This is a whole-arch shell (teeth fused to gum), not per-tooth")
    print("segmented meshes -- toothsim.interpolate needs individual tooth")
    print("meshes named by ID (UL1.stl, etc). Segment each arch in")
    print("Meshmixer/Blender before it can feed the simulation pipeline.")

    if args.out_dir is not None:
        args.out_dir.mkdir(parents=True, exist_ok=True)
        upper_out = args.out_dir / "arch_upper.stl"
        lower_out = args.out_dir / "arch_lower.stl"
        arches.upper.export(upper_out)
        arches.lower.export(lower_out)
        print()
        print(f"Wrote {upper_out}")
        print(f"Wrote {lower_out}")


if __name__ == "__main__":
    main()
