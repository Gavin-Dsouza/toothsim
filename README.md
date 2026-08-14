# Teeth Progression Simulator

Simulates the week-by-week (or aligner-tray-by-tray) movement of teeth from
their current position to a planned final arrangement, using manually
segmented tooth meshes as input.

## Status with your actual scan

Verified against your real iTero "locked occlusion" export (not a mock):

- **Loading + arch splitting** (`toothsim.scan`) — works. The file splits
  into two disconnected components; the upper is unambiguously identifiable
  by its palate (reaches Z ~24mm vs. the lower's Z ~5mm).
- **Rendering** (`toothsim.render` + `blender/render_stage.py`) — works.
  Blender is now installed (`brew install --cask blender`, 5.2.0 LTS), and
  the render script needed a real fix for it: Blender 5.x removed the
  `bpy.ops.import_mesh.stl/.ply` operators I originally wrote this against,
  in favor of `bpy.ops.wm.stl_import`/`.ply_import`. Fixed and re-verified —
  both arches render as recognizable, correctly-framed teeth (camera now
  auto-fits to each mesh's real bounding box instead of a guessed position).
- **Automatic per-tooth segmentation — attempted, did not work reliably.**
  I tried curvature-based groove detection (Blender/trimesh curvature
  measures) to auto-split each arch into individual teeth. Visually
  inspecting the curvature field on your actual scan, the interdental
  grooves don't stand out cleanly enough from scan noise to threshold
  reliably — a forced segmentation would risk silently wrong tooth
  boundaries, which is worse than none for something feeding real
  measurements. I did not ship this; it needs either manual segmentation
  (Meshmixer/Blender, as originally planned — individual teeth are clearly
  visible by eye in the renders) or a proper trained dental-segmentation
  model, which is out of scope here.

What the pipeline still can't do on your teeth, and why no code can fix it:

1. **Per-tooth segmentation.** Per above — still needs manual work.
2. **A target arrangement.** The export's `TreatmentStage` metadata is `0` —
   this is the pre-treatment scan only. There's no planned final position in
   this export to animate toward. That comes later, once Invisalign/ClinCheck
   produces a treatment plan from this scan (or from a second scan taken
   after that plan exists). This is clinical treatment-planning data — I
   won't fabricate a plausible-looking target, since a wrong one would be
   actively misleading dressed up as your real treatment plan.

See "What's left" at the bottom for the concrete path from here to a working
simulation. The gallery JPEGs in the OrthoCAD export are 2D reference
photos, not simulation input.

## How it works

1. You segment individual teeth in Meshmixer/Blender for both the
   **current** scan and the **target** arrangement, and export each tooth as
   its own mesh, named by tooth ID (e.g. `UL1.stl`, `UR3.stl`) into
   `data/current/` and `data/target/`. If you're starting from a combined
   whole-arch export like an iTero "locked occlusion" file, run
   `scripts/inspect_scan.py` first to split it into upper/lower arches.
2. `toothsim.io` loads and matches those meshes by tooth ID across the two
   directories.
3. For each matched tooth, `toothsim.interpolate` registers the current mesh
   onto the target mesh (ICP) and decomposes the result into a rotation
   about the tooth's own centroid plus a translation of that centroid — the
   natural way to describe "a tooth turning while drifting."
4. That start/end pose is walked across N stages with an easing curve
   (default `ease_in_out_cubic`) instead of linear interpolation, since real
   tooth movement isn't constant-speed.
5. `toothsim.stages` combines every tooth's per-stage pose into one mesh per
   stage. `toothsim.manifest` maps each stage to a calendar week/date.
   `toothsim.validate` flags unrealistic per-stage movement rates and
   tooth-tooth collisions. `toothsim.render` drives Blender headless to
   render each stage from a fixed camera.

## Project layout

```
src/toothsim/
  easing.py       Easing curve functions (shape stage progress, not constant speed)
  interpolate.py  Per-tooth transform computation + stage interpolation
  io.py           Load/match tooth meshes by ID between current and target sets
  scan.py         Split a combined whole-arch export into labeled upper/lower meshes
  stages.py       Combine per-tooth stage poses into one mesh per stage
  manifest.py     Map stages to calendar weeks/dates, write manifest CSV
  render.py       Drive Blender headless to render each stage
  validate.py     Flag unrealistic per-stage movement / tooth-tooth collisions

data/
  current/        Your segmented current-position tooth meshes (gitignored — real scan data)
  target/          Your segmented target-position tooth meshes (gitignored — real scan data)
  output/stages/   Generated per-stage combined meshes (gitignored)
  output/renders/  Generated per-stage renders (gitignored)

blender/           bpy scripts invoked via `blender --background --python ...`
scripts/           CLI entry points tying the pipeline together
tests/             pytest suite
```

## Setup

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
```

Notes:
- `trimesh`'s ICP path needs `rtree` for nearest-surface queries, and its
  mesh-splitting (used by `toothsim.scan`) needs `networkx` — both are core
  dependencies, installed automatically.
- Collision checking (`toothsim.validate.check_collisions`) needs the
  optional `collision` extra: `pip install -e ".[dev,collision]"` (pulls in
  `python-fcl`). Without it, `check_collisions` raises a clear error telling
  you to install it, rather than failing obscurely.
- Rendering (`toothsim.render`) shells out to a `blender` binary on PATH.
  Verified against Blender 5.2.0 LTS (`brew install --cask blender`) with a
  real mesh: camera auto-fits to the mesh's bounding box, so it frames
  arbitrary tooth/arch sizes without manual tuning.

## Running tests

```bash
source .venv/bin/activate
pytest
```

## Inspecting a raw scan export

```bash
python scripts/inspect_scan.py path/to/export.stl --out-dir data/current
```

Loads a combined whole-arch export (e.g. an iTero "locked occlusion, both
jaws" STL), splits it into upper/lower arch meshes, prints vertex/face
counts and bounds, and optionally writes the split arches out. This gets you
from "one raw scan file" to "two labeled arch meshes" — it does not segment
individual teeth, which still needs to happen manually.

## Using the interpolation module

```python
import trimesh
from toothsim.interpolate import compute_tooth_transform, generate_stage_matrices, apply_stage_transform

current = trimesh.load("data/current/UL1.stl")
target = trimesh.load("data/target/UL1.stl")

transform = compute_tooth_transform(current, target, tooth_id="UL1")
print(transform.translation_distance_mm, transform.rotation_angle_deg, transform.fit_cost)

stages = generate_stage_matrices(transform, n_stages=20, easing="ease_in_out_cubic")
for stage in stages:
    moved = apply_stage_transform(current, stage)
    # moved.export(f"data/output/stages/UL1_stage{stage.stage_index:02d}.stl")
```

`fit_cost` (mean squared point-to-surface distance from ICP) is a cheap
sanity check per tooth — if it's unexpectedly high, the current/target
meshes probably aren't the same tooth, aren't in the same coordinate frame,
or the target pose is far enough from current that ICP's translation-only
initial guess didn't converge to the right local minimum.

## Using the io module

```python
from toothsim.io import load_tooth_meshes, match_tooth_sets

current = load_tooth_meshes("data/current")
target = load_tooth_meshes("data/target")

# expected_target_only: tooth IDs planned to appear (prosthetic slots) that
# have no current-position mesh because the tooth isn't there yet.
matched = match_tooth_sets(current, target, expected_target_only=["UL5", "UR5"])

for tooth_id, (current_mesh, target_mesh) in matched.pairs.items():
    ...  # feed into compute_tooth_transform
```

Any tooth present in `current` without a matching `target` raises (no
planned pose to stage toward). Any tooth present in `target` without a
matching `current` raises *unless* its ID is listed in
`expected_target_only` — that's the deliberate escape hatch for the two
missing-tooth prosthetic slots.

## One command: segmented teeth in, a video out

Once `data/current/` and `data/target/` (or `data/synthetic_target/`) have
matched per-tooth meshes, this runs the entire pipeline — registration,
staging, manifest, Blender renders, video assembly — and produces one MP4:

```bash
python scripts/run_pipeline.py \
    --current data/current --target data/target \
    --n-stages 104 --weeks-per-stage 1 \
    --output data/output
open data/output/progression.mp4
```

`--n-stages`/`--weeks-per-stage` are what you're actually choosing when you
say "over 2 years" — e.g. 104 stages at 1 week each. Nothing here calculates
a *realistic* timeline for your case; that number only means something once
it comes from a real treatment plan. `--fps` controls video playback speed,
not real time (default 2 fps: a 104-stage run plays in ~52 seconds). This
requires segmented per-tooth meshes already in place — it does not segment
anything itself. Verified end-to-end against synthetic test teeth (not
mocked): registration, staging, rendering, and video assembly all run for
real and produce a playable, correctly-encoded MP4.

## Putting it together: stages, manifest, validation (the manual version)

`scripts/run_pipeline.py` above is this same sequence wrapped into one
command; reach for the pieces directly if you want to inspect/customize a
step (e.g. run collision checks per-tooth instead of on the combined mesh):

```python
import datetime as dt
from toothsim.interpolate import compute_tooth_transform
from toothsim.io import load_tooth_meshes, match_tooth_sets
from toothsim.stages import build_stage_meshes
from toothsim.manifest import build_manifest, write_manifest_csv
from toothsim.validate import check_movement_rates, check_collisions

current = load_tooth_meshes("data/current")
target = load_tooth_meshes("data/target")
matched = match_tooth_sets(current, target, expected_target_only=["UL5", "UR5"])

n_stages = 20
transforms = {
    tooth_id: compute_tooth_transform(cur, tgt, tooth_id=tooth_id)
    for tooth_id, (cur, tgt) in matched.pairs.items()
}

violations = check_movement_rates(transforms, n_stages=n_stages, weeks_per_stage=1.0)
for v in violations:
    print(f"{v.tooth_id}: {v.mm_per_week:.2f}mm/wk, {v.deg_per_week:.1f}deg/wk (over limit)")

stages = build_stage_meshes(matched, transforms, n_stages=n_stages)
for stage in stages:
    stage.mesh.export(f"data/output/stages/stage_{stage.index:02d}.stl")
    collisions = check_collisions({"combined": stage.mesh})  # or per-tooth meshes for pairwise detail

manifest = build_manifest(n_stages=n_stages, start_date=dt.date.today(), weeks_per_stage=1.0)
write_manifest_csv(manifest, "data/output/manifest.csv")
```

`toothsim.render.render_stages` then takes the exported stage meshes and
renders each one via headless Blender.

## Running the pipeline before you have a real target

**`toothsim.synthetic_target` is not a treatment plan.** It has no
knowledge of your bite, jaw joints, roots, or anything a real orthodontist
would consider. It does exactly one geometric thing: fits a smooth curve
through your current tooth centroids and evenly respaces them along it,
leaving rotation and vertical position untouched. It exists so you can
exercise the whole pipeline — registration, staging, manifest, rendering —
before you have a real target, not to tell you what your teeth "should" do.
It prints a warning every time it's called, and writes to
`data/synthetic_target/`, never `data/target/`, so a real ClinCheck export
can never get mixed up with it.

```python
from toothsim.io import load_tooth_meshes
from toothsim.synthetic_target import fit_idealized_arch, write_synthetic_target

current = load_tooth_meshes("data/current")

# List every tooth ID physically in order around the arch (e.g. last molar
# on one side through to the last molar on the other) -- order matters,
# it's how the curve fit knows what follows what.
order = ["T0", "T1", "T2", "T3", "T4", "T5", "T6"]  # replace with your real IDs, in arch order

synthetic_target = fit_idealized_arch(current, order, smoothing=50.0)
write_synthetic_target(synthetic_target, "data/synthetic_target")
```

Then point the "Putting it together" example above at
`data/synthetic_target` instead of `data/target` to run the full pipeline
end-to-end. When you get a real target later, switch back to `data/target`
and never look at synthetic output again as if it meant anything clinical.

## What's left to run this on your actual teeth

Everything code-side is built and tested (36/36 tests, including a real
Blender render). What's left is real-world input this can't generate:

1. **Get your Invisalign/ClinCheck treatment plan** (real use) **or use
   `toothsim.synthetic_target`** (to exercise the pipeline now). For the
   real thing, ask your orthodontist's office for the target tooth
   arrangement — a ClinCheck export, or STL exports of each planned aligner
   stage. Without one or the other there's no destination to animate toward.
2. **Segment individual teeth from the current scan (and the target, if
   real).** `data/current/arch_upper.stl` and `arch_lower.stl` (already
   split from your real scan) are the starting point. Autodesk pulled the
   Mac Meshmixer installer (a security issue was found in it), so use
   Blender instead — already installed here — with face-select + Separate +
   Export. Cut each arch into one mesh per tooth, named by tooth ID, into
   `data/current/` (and `data/target/` for a real target). This is manual;
   automatic segmentation didn't clear the bar for real use (see above).
3. **Run the pipeline** (the "Putting it together" example above) once both
   directories have matched per-tooth meshes — `expected_target_only` for
   the two prosthetic slots if those are still part of your case.
4. **Sanity-check the output** with `check_movement_rates` /
   `check_collisions` before trusting any given staging, and eyeball the
   renders — easing/stage-count choices that look fine numerically can still
   look wrong animated.

Segmentation (step 2) still can't be shortcut safely — it's manual, and
that's the actual gap between "code that works" and "your teeth staged,"
not missing plumbing. Step 1 now has a working synthetic option so you're
not blocked waiting on it.
