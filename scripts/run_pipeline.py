"""Run the full toothsim pipeline end-to-end: segmented teeth in, a video out.

Usage:
    python scripts/run_pipeline.py \\
        --current data/current --target data/target \\
        --n-stages 104 --weeks-per-stage 1 \\
        --output data/output

Requires per-tooth segmented meshes already in --current and --target
(matched by filename/tooth ID) -- this script does not segment teeth. If
--target is data/synthetic_target, remember that's a non-clinical geometric
placeholder, not a real treatment plan (see toothsim.synthetic_target).
"""

from __future__ import annotations

import argparse
import datetime as dt
from pathlib import Path

from toothsim.interpolate import compute_tooth_transform
from toothsim.io import load_tooth_meshes, match_tooth_sets
from toothsim.manifest import build_manifest, write_manifest_csv
from toothsim.render import render_stages
from toothsim.stages import build_stage_meshes
from toothsim.validate import check_movement_rates
from toothsim.video import assemble_video


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--current", type=Path, default=Path("data/current"))
    parser.add_argument("--target", type=Path, default=Path("data/target"))
    parser.add_argument("--output", type=Path, default=Path("data/output"))
    parser.add_argument("--n-stages", type=int, default=20)
    parser.add_argument("--weeks-per-stage", type=float, default=1.0)
    parser.add_argument("--fps", type=float, default=2.0, help="video playback speed, not real time")
    parser.add_argument(
        "--expected-target-only",
        type=str,
        default="",
        help="comma-separated tooth IDs present only in --target (e.g. prosthetic slots)",
    )
    args = parser.parse_args()

    expected_target_only = [t.strip() for t in args.expected_target_only.split(",") if t.strip()]

    print(f"Loading current teeth from {args.current} ...")
    current = load_tooth_meshes(args.current)
    print(f"Loading target teeth from {args.target} ...")
    target = load_tooth_meshes(args.target)
    if not current or not target:
        raise SystemExit(
            f"No tooth meshes found (current: {len(current)}, target: {len(target)}). "
            "Segment individual teeth first -- see README."
        )

    matched = match_tooth_sets(current, target, expected_target_only=expected_target_only)
    print(f"Matched {len(matched.pairs)} teeth" + (f", {len(matched.target_only)} target-only" if matched.target_only else ""))

    print("Registering current -> target per tooth (ICP) ...")
    transforms = {
        tooth_id: compute_tooth_transform(cur, tgt, tooth_id=tooth_id)
        for tooth_id, (cur, tgt) in matched.pairs.items()
    }
    for tooth_id, t in transforms.items():
        print(f"  {tooth_id}: {t.translation_distance_mm:.2f}mm, {t.rotation_angle_deg:.1f}deg, fit_cost={t.fit_cost:.4g}")

    violations = check_movement_rates(transforms, n_stages=args.n_stages, weeks_per_stage=args.weeks_per_stage)
    for v in violations:
        print(f"  WARNING {v.tooth_id}: {v.mm_per_week:.2f}mm/wk / {v.deg_per_week:.1f}deg/wk exceeds sanity limits")

    stages_dir = args.output / "stages"
    stages_dir.mkdir(parents=True, exist_ok=True)
    print(f"Building {args.n_stages} stages ...")
    stages = build_stage_meshes(matched, transforms, n_stages=args.n_stages)
    stage_mesh_paths = {}
    for stage in stages:
        p = stages_dir / f"stage_{stage.index:02d}.stl"
        stage.mesh.export(p)
        stage_mesh_paths[stage.index] = p

    manifest = build_manifest(n_stages=args.n_stages, start_date=dt.date.today(), weeks_per_stage=args.weeks_per_stage)
    write_manifest_csv(manifest, args.output / "manifest.csv")
    print(f"Wrote manifest: {args.output / 'manifest.csv'}")

    renders_dir = args.output / "renders"
    print("Rendering stages via Blender (this can take a while) ...")
    rendered = render_stages(stage_mesh_paths, renders_dir)

    ordered_frames = [rendered[i] for i in sorted(rendered)]
    video_path = args.output / "progression.mp4"
    print("Assembling video ...")
    assemble_video(ordered_frames, video_path, fps=args.fps)

    print(f"\nDone: {video_path}")


if __name__ == "__main__":
    main()
