"""Сборка видеофайла MP4 из кадров с помощью imageio-ffmpeg."""

import imageio_ffmpeg
import numpy as np

from core.renderer import render_project_frame


class ExportCancelled(Exception):
    """Пользователь отменил экспорт."""


def frame_count(project):
    """Сколько кадров будет в видео."""
    return int(round(project.total_duration() * project.style.fps))


def export_video(project, path, progress=None, is_cancelled=None):
    """Рисует все кадры проекта и записывает их в файл MP4.

    progress(текущий_кадр, всего_кадров) — вызывается после каждого кадра.
    is_cancelled() — если вернёт True, экспорт прерывается.
    """
    errors = project.validate()
    if errors:
        raise ValueError("\n".join(errors))

    style = project.style
    total = frame_count(project)
    writer = imageio_ffmpeg.write_frames(
        str(path),
        (style.width, style.height),
        fps=style.fps,
        codec="libx264",
        pix_fmt_in="rgb24",
        pix_fmt_out="yuv420p",   # формат, который открывают все плееры
        macro_block_size=8,      # 1080 делится на 8, но не на 16
        quality=8,
        ffmpeg_log_level="error",
    )
    writer.send(None)            # запуск процесса ffmpeg
    try:
        for index in range(total):
            if is_cancelled and is_cancelled():
                raise ExportCancelled()
            frame = render_project_frame(project, index / style.fps)
            writer.send(np.asarray(frame, dtype=np.uint8))
            if progress:
                progress(index + 1, total)
    finally:
        writer.close()
    return total


def export_frame(project, t, path):
    """Сохраняет один кадр в картинку PNG."""
    render_project_frame(project, t).save(path)
