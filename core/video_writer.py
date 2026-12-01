"""Сборка видеофайла MP4 из кадров с помощью imageio-ffmpeg."""

import imageio_ffmpeg
import numpy as np

from core.renderer import render_project_frame


class ExportCancelled(Exception):
    """Пользователь отменил экспорт."""


def frame_count(project):
    """Сколько кадров будет в видео."""
    return int(round(project.total_duration() * project.style.fps))


def export_video(project, path, progress=None, is_cancelled=None, transparent=False):
    """Рисует все кадры проекта и записывает их в видеофайл.

    transparent=False — MP4 (H.264) с фоном, открывается любым плеером.
    transparent=True — MOV (QuickTime Animation) с прозрачным фоном,
    чтобы положить титры поверх своего видео в видеоредакторе.
    progress(текущий_кадр, всего_кадров) — вызывается после каждого кадра.
    is_cancelled() — если вернёт True, экспорт прерывается.
    """
    errors = project.validate()
    if errors:
        raise ValueError("\n".join(errors))

    style = project.style
    total = frame_count(project)
    if transparent:
        # кодек qtrle встроен в ffmpeg и хранит альфа-канал (прозрачность)
        settings = dict(codec="qtrle", pix_fmt_in="rgba", pix_fmt_out="argb", quality=None)
    else:
        settings = dict(codec="libx264", pix_fmt_in="rgb24",
                        pix_fmt_out="yuv420p",   # формат, который открывают все плееры
                        quality=8)
    writer = imageio_ffmpeg.write_frames(
        str(path),
        (style.width, style.height),
        fps=style.fps,
        macro_block_size=8,      # 1080 делится на 8, но не на 16
        ffmpeg_log_level="error",
        **settings,
    )
    writer.send(None)            # запуск процесса ffmpeg
    try:
        for index in range(total):
            if is_cancelled and is_cancelled():
                raise ExportCancelled()
            frame = render_project_frame(project, index / style.fps, transparent)
            writer.send(np.asarray(frame, dtype=np.uint8))
            if progress:
                progress(index + 1, total)
    finally:
        writer.close()
    return total


def export_frame(project, t, path, transparent=False):
    """Сохраняет один кадр в картинку PNG (при transparent — с прозрачностью)."""
    render_project_frame(project, t, transparent).save(path)
