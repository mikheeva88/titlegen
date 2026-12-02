"""Тесты отрисовки кадров."""

import numpy as np

from core.renderer import render_frame, render_preview
from core.scene import Project, Scene, Style


def bright_pixels(image):
    """Сколько светлых точек (текста) в кадре на чёрном фоне."""
    return int((np.asarray(image.convert("L")) > 128).sum())


def test_frame_size():
    image = render_frame(Style(), Scene(), 1.0)
    assert image.size == (1280, 720)


def test_fade_first_frame_is_empty():
    image = render_frame(Style(), Scene(effect="fade"), 0.0)
    assert bright_pixels(image) == 0


def test_text_visible_in_middle():
    image = render_frame(Style(), Scene(effect="fade", duration=3), 1.5)
    assert bright_pixels(image) > 100


def test_scroll_starts_below_frame():
    image = render_frame(Style(), Scene(effect="scroll", duration=10), 0.0)
    assert bright_pixels(image) == 0


def test_background_color():
    image = render_frame(Style(bg_color="#FF0000"), Scene(effect="fade"), 0.0)
    assert image.getpixel((5, 5)) == (255, 0, 0)


def test_preview_is_small():
    project = Project(scenes=[Scene()])
    assert render_preview(project, 1.0, 480).width == 480


def test_long_line_fits_frame():
    """Длинная строка не должна выходить за края кадра."""
    text = "Очень длинная строка титров, которая не помещается в ширину кадра целиком"
    image = render_frame(Style(), Scene(text=text, effect="none"), 1.0)
    pixels = np.asarray(image)
    # три крайних столбца слева и справа должны остаться чёрными
    assert pixels[:, :3].max() == 0
    assert pixels[:, -3:].max() == 0


def test_transparent_frame():
    """Без фона: углы кадра прозрачные, текст — непрозрачный."""
    image = render_frame(Style(), Scene(effect="none"), 1.0, transparent=True)
    assert image.mode == "RGBA"
    alpha = np.asarray(image.getchannel("A"))
    assert alpha[0, 0] == 0
    assert alpha.max() == 255


def test_pause_frame_is_empty():
    image = render_frame(Style(), Scene(text="", effect="pause"), 1.0, transparent=True)
    assert np.asarray(image.getchannel("A")).max() == 0


def test_bottom_position():
    """Текст «Внизу» находится в нижней четверти кадра."""
    image = render_frame(Style(), Scene(text="Подпись", effect="none", position="bottom"), 1.0)
    rows = np.where(np.asarray(image.convert("L")).max(axis=1) > 128)[0]
    assert rows.min() > 720 * 0.75
