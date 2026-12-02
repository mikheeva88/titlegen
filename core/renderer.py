"""Отрисовка одного кадра титров с помощью библиотеки Pillow."""

import dataclasses
from functools import lru_cache
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont, ImageOps

from core import effects
from core.scene import FONTS

LINE_SPACING = 1.25      # межстрочный интервал
BOTTOM_MARGIN = 0.08     # отступ снизу для положения «Внизу» (доля высоты)
HEADING_SCALE = 1.3      # во сколько раз заголовок (строка с #) крупнее
MARGIN = 0.05            # поля по краям кадра (доля ширины)
# Запасные шрифты с кириллицей, если шрифта Windows нет (Linux, macOS)
FALLBACK_FONTS = ("DejaVuSans.ttf", "LiberationSans-Regular.ttf", "Arial.ttf")


@lru_cache(maxsize=64)
def load_font(font_name, size):
    """Загружает шрифт по названию из списка FONTS (с кэшированием)."""
    candidates = [FONTS.get(font_name, "arial.ttf")] + list(FALLBACK_FONTS)
    for file_name in candidates:
        try:
            return ImageFont.truetype(file_name, size)
        except OSError:
            continue
    return ImageFont.load_default(size)


@lru_cache(maxsize=8)
def load_background(path, width, height):
    """Открывает картинку фона и подгоняет её под размер кадра."""
    image = Image.open(path).convert("RGB")
    return ImageOps.fit(image, (width, height))


def make_background(style):
    """Фон кадра: картинка, если она задана и существует, иначе цвет."""
    if style.bg_image and Path(style.bg_image).is_file():
        return load_background(style.bg_image, style.width, style.height).copy()
    return Image.new("RGB", (style.width, style.height), style.bg_color)


def wrap_line(draw, text, font, max_width):
    """Переносит строку по словам, чтобы она помещалась в max_width."""
    words = text.split()
    if not words:
        return [""]
    lines = []
    current = words[0]
    for word in words[1:]:
        candidate = current + " " + word
        if draw.textlength(candidate, font=font) <= max_width:
            current = candidate
        else:
            lines.append(current)
            current = word
    lines.append(current)
    return lines


def layout_text(text, style, draw):
    """Разбивает текст на строки и считает их размеры.

    Возвращает список словарей {text, font, width, height}.
    Строка, начинающаяся с '#', — заголовок (крупнее).
    Пустая строка — отступ.
    """
    base_font = load_font(style.font_name, style.font_size)
    heading_font = load_font(style.font_name, int(style.font_size * HEADING_SCALE))
    max_width = style.width * (1 - 2 * MARGIN)
    lines = []
    for raw in text.splitlines():
        is_heading = raw.startswith("#")
        content = raw.lstrip("#").strip() if is_heading else raw.strip()
        font = heading_font if is_heading else base_font
        size = font.size
        if not content:
            lines.append({"text": "", "font": font, "width": 0,
                          "height": int(size * 0.6)})
            continue
        for part in wrap_line(draw, content, font, max_width):
            width = int(draw.textlength(part, font=font))
            lines.append({"text": part, "font": font, "width": width,
                          "height": int(size * LINE_SPACING)})
    return lines


def text_height(lines):
    return sum(line["height"] for line in lines)


def cut_lines(lines, visible_chars):
    """Оставляет только первые visible_chars символов (для печатной машинки)."""
    result = []
    left = visible_chars
    for line in lines:
        if left <= 0:
            break
        piece = dict(line)
        piece["text"] = line["text"][:left]
        left -= len(line["text"])
        result.append(piece)
    return result


def draw_lines(layer, lines, top, style, full_lines=None):
    """Рисует строки по центру кадра, начиная с координаты top.

    full_lines — полные строки (для печатной машинки), чтобы текст
    не «прыгал» по горизонтали, пока печатается.
    """
    draw = ImageDraw.Draw(layer)
    y = top
    for index, line in enumerate(lines):
        reference = full_lines[index] if full_lines else line
        x = (style.width - reference["width"]) // 2
        if line["text"]:
            draw.text((x, y), line["text"], font=line["font"], fill=style.text_color)
        y += line["height"]


def apply_alpha(layer, alpha):
    """Делает слой с текстом полупрозрачным (alpha от 0 до 1)."""
    if alpha >= 1:
        return layer
    channel = layer.getchannel("A").point(lambda a: int(a * alpha))
    layer.putalpha(channel)
    return layer


def render_frame(style, scene, t, transparent=False):
    """Рисует кадр сцены scene в момент t (секунды от начала сцены).

    transparent=True — без фона: кадр RGBA с прозрачностью (для MOV).
    """
    if transparent:
        frame = Image.new("RGBA", (style.width, style.height), (0, 0, 0, 0))
    else:
        frame = make_background(style).convert("RGBA")
    mode = "RGBA" if transparent else "RGB"
    if scene is None:
        return frame.convert(mode)
    if scene.effect == "pause":
        return frame.convert(mode)       # пауза: только фон (или пустота)
    layer = Image.new("RGBA", frame.size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(layer)
    lines = layout_text(scene.text, style, draw)
    block_height = text_height(lines)
    if scene.position == "bottom":
        top = style.height - block_height - int(style.height * BOTTOM_MARGIN)
    else:
        top = (style.height - block_height) // 2
    alpha = 1.0

    if scene.effect == "fade":
        alpha = effects.fade_alpha(t, scene.duration)
        draw_lines(layer, lines, top, style)
    elif scene.effect == "typewriter":
        total = sum(len(line["text"]) for line in lines)
        visible = effects.typewriter_chars(t, scene.duration, total)
        draw_lines(layer, cut_lines(lines, visible), top, style, full_lines=lines)
    elif scene.effect == "slide":
        offset = effects.slide_offset(t, style.height)
        alpha = min(1.0, effects.fade_alpha(t, scene.duration))
        draw_lines(layer, lines, top + offset, style)
    elif scene.effect == "scroll":
        y = effects.scroll_y(t, scene.duration, style.height, block_height)
        draw_lines(layer, lines, y, style)
    else:  # "none"
        draw_lines(layer, lines, top, style)

    layer = apply_alpha(layer, alpha)
    return Image.alpha_composite(frame, layer).convert(mode)


def render_project_frame(project, t, transparent=False):
    """Кадр всего проекта в момент t (секунды от начала видео)."""
    scene, local_t = project.scene_at(t)
    return render_frame(project.style, scene, local_t, transparent)


def checkerboard(width, height, cell=12):
    """Серая «шахматка» — так в редакторах принято показывать прозрачность."""
    board = Image.new("RGB", (width, height), "#CCCCCC")
    draw = ImageDraw.Draw(board)
    for y in range(0, height, cell):
        for x in range((y // cell) % 2 * cell, width, cell * 2):
            draw.rectangle([x, y, x + cell - 1, y + cell - 1], fill="#999999")
    return board


def preview_style(style, max_width):
    """Уменьшенная копия оформления для быстрого предпросмотра."""
    scale = max_width / style.width
    if scale >= 1:
        return style
    return dataclasses.replace(
        style,
        width=int(style.width * scale),
        height=int(style.height * scale),
        font_size=max(6, int(style.font_size * scale)),
    )


def render_preview(project, t, max_width=480, transparent=False):
    """Быстрый кадр для окна предпросмотра.

    При прозрачном фоне кадр показывается поверх «шахматки».
    """
    scene, local_t = project.scene_at(t)
    small = preview_style(project.style, max_width)
    frame = render_frame(small, scene, local_t, transparent)
    if not transparent:
        return frame
    board = checkerboard(small.width, small.height).convert("RGBA")
    return Image.alpha_composite(board, frame).convert("RGB")
