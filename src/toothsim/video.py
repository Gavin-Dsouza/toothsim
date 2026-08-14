"""Assemble per-stage renders into a single watchable video."""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path


def assemble_video(
    frame_paths: list[Path | str],
    output_path: Path | str,
    fps: float = 2.0,
    ffmpeg_executable: str = "ffmpeg",
) -> Path:
    """Stitch ordered per-stage PNG renders into an MP4.

    `frame_paths` must already be in playback order (stage 0 first). `fps`
    is frames-per-second of the *video*, not a real-world rate -- at the
    default 2 fps, a 20-stage treatment plays in 10 seconds.
    """
    resolved = shutil.which(ffmpeg_executable)
    if resolved is None:
        raise FileNotFoundError(
            f"{ffmpeg_executable!r} not found on PATH. Install it "
            "(e.g. `brew install ffmpeg`) or pass its full path via "
            "ffmpeg_executable."
        )
    if not frame_paths:
        raise ValueError("frame_paths is empty -- nothing to assemble")

    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    # ffmpeg's image2 demuxer wants a single glob/pattern, not an arbitrary
    # file list, so give it a concat-demuxer script instead -- works
    # regardless of how the frames are named.
    concat_script = output_path.with_suffix(".ffconcat.txt")
    frame_duration = 1.0 / fps
    with concat_script.open("w") as f:
        f.write("ffconcat version 1.0\n")
        for frame in frame_paths:
            f.write(f"file '{Path(frame).resolve()}'\n")
            f.write(f"duration {frame_duration}\n")
        # ffmpeg's concat demuxer ignores the last entry's duration unless
        # the file is listed once more after it.
        f.write(f"file '{Path(frame_paths[-1]).resolve()}'\n")

    subprocess.run(
        [
            resolved,
            "-y",
            "-f", "concat",
            "-safe", "0",
            "-i", str(concat_script),
            "-vf", "pad=ceil(iw/2)*2:ceil(ih/2)*2",  # even dimensions, required by yuv420p
            "-pix_fmt", "yuv420p",
            str(output_path),
        ],
        check=True,
        capture_output=True,
    )
    concat_script.unlink()
    return output_path
