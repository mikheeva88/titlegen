"""Тест экспорта видео (создаёт настоящий короткий MP4)."""

import imageio_ffmpeg
import pytest

from core.scene import Project, Scene, Style
from core.video_writer import ExportCancelled, export_video, frame_count


def short_project():
    return Project(style=Style(width=848, height=480, fps=24),
                   scenes=[Scene("Тест", "fade", 1.0)])


def test_frame_count():
    assert frame_count(short_project()) == 24


def test_export_creates_mp4(tmp_path):
    path = tmp_path / "out.mp4"
    calls = []
    export_video(short_project(), path, progress=lambda d, t: calls.append(d))
    assert path.exists() and path.stat().st_size > 1000
    assert calls[-1] == 24
    frames, seconds = imageio_ffmpeg.count_frames_and_secs(str(path))
    assert frames == 24


def test_export_invalid_project(tmp_path):
    with pytest.raises(ValueError):
        export_video(Project(), tmp_path / "empty.mp4")


def test_export_cancel(tmp_path):
    with pytest.raises(ExportCancelled):
        export_video(short_project(), tmp_path / "c.mp4", is_cancelled=lambda: True)


def test_export_transparent_mov(tmp_path):
    """MOV с прозрачным фоном: кадров столько же, угол кадра прозрачный."""
    path = tmp_path / "out.mov"
    export_video(short_project(), path, transparent=True)
    frames, seconds = imageio_ffmpeg.count_frames_and_secs(str(path))
    assert frames == 24
    reader = imageio_ffmpeg.read_frames(str(path), pix_fmt="rgba", bpp=4)
    meta = next(reader)
    width, height = meta["size"]
    first = next(reader)                 # байты первого кадра RGBA
    reader.close()
    assert first[3] == 0                 # альфа левого верхнего пикселя = 0
    assert len(first) == width * height * 4
