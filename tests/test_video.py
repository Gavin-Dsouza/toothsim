import shutil

import pytest
from PIL import Image

from toothsim.video import assemble_video

ffmpeg_available = pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="ffmpeg not installed")


def make_frames(tmp_path, n=5):
    paths = []
    for i in range(n):
        p = tmp_path / f"frame_{i:02d}.png"
        Image.new("RGB", (64, 48), color=(i * 20, 0, 0)).save(p)
        paths.append(p)
    return paths


def test_assemble_video_raises_clear_error_when_ffmpeg_missing(tmp_path):
    frames = make_frames(tmp_path)
    with pytest.raises(FileNotFoundError, match="not found on PATH"):
        assemble_video(frames, tmp_path / "out.mp4", ffmpeg_executable="definitely-not-real-xyz")


def test_assemble_video_rejects_empty_frame_list(tmp_path):
    with pytest.raises(ValueError, match="empty"):
        assemble_video([], tmp_path / "out.mp4")


@ffmpeg_available
def test_assemble_video_produces_a_real_video(tmp_path):
    frames = make_frames(tmp_path, n=6)
    out = tmp_path / "out.mp4"

    result = assemble_video(frames, out, fps=2.0)

    assert result == out
    assert out.exists()
    assert out.stat().st_size > 1000  # a real encoded video, not an empty/failed file
