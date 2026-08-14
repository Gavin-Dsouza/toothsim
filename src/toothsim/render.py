"""Drive Blender headless to render each stage's combined mesh from a fixed camera."""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

BLENDER_SCRIPT = Path(__file__).resolve().parents[2] / "blender" / "render_stage.py"


def render_stage(
    mesh_path: Path | str,
    output_path: Path | str,
    blender_executable: str = "blender",
) -> None:
    """Render `mesh_path` to `output_path` via a headless Blender subprocess.

    Raises FileNotFoundError up front with an actionable message if
    `blender_executable` isn't on PATH, rather than letting subprocess fail
    with an opaque error.
    """
    resolved = shutil.which(blender_executable)
    if resolved is None:
        raise FileNotFoundError(
            f"{blender_executable!r} not found on PATH. Install Blender "
            "(https://www.blender.org/download/) or pass its full path via "
            "blender_executable."
        )

    subprocess.run(
        [
            resolved,
            "--background",
            "--python",
            str(BLENDER_SCRIPT),
            "--",
            str(mesh_path),
            str(output_path),
        ],
        check=True,
    )


def render_stages(
    mesh_paths: dict[int, Path | str],
    output_dir: Path | str,
    blender_executable: str = "blender",
) -> dict[int, Path]:
    """Render every stage mesh in `mesh_paths` (stage index -> mesh file) to `output_dir`."""
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    rendered = {}
    for stage_index, mesh_path in mesh_paths.items():
        out = output_dir / f"stage_{stage_index:02d}.png"
        render_stage(mesh_path, out, blender_executable=blender_executable)
        rendered[stage_index] = out
    return rendered
