"""Функции анимации титров.

Все функции «чистые»: получают время и размеры, возвращают число.
Поэтому их легко проверить модульными тестами.
"""

FADE_TIME = 0.7      # длительность появления/исчезновения, с
SLIDE_TIME = 0.8     # длительность выезда, с
TYPE_PART = 0.6      # доля сцены, за которую «печатается» весь текст


def clamp(value, low=0.0, high=1.0):
    """Ограничивает значение отрезком [low, high]."""
    return max(low, min(high, value))


def ease_out(x):
    """Плавное замедление в конце движения (кубическая кривая)."""
    x = clamp(x)
    return 1 - (1 - x) ** 3


def fade_alpha(t, duration, fade=FADE_TIME):
    """Прозрачность текста от 0 до 1: плавно появляется и исчезает."""
    fade = min(fade, duration / 2)
    if fade <= 0:
        return 1.0
    appear = t / fade
    disappear = (duration - t) / fade
    return clamp(min(appear, disappear))


def typewriter_chars(t, duration, total_chars):
    """Сколько символов уже «напечатано» к моменту t."""
    if total_chars <= 0:
        return 0
    type_time = duration * TYPE_PART
    part = clamp(t / type_time) if type_time > 0 else 1.0
    return int(round(part * total_chars))


def slide_offset(t, frame_height, slide_time=SLIDE_TIME):
    """Сдвиг текста вниз в пикселях: от трети кадра до 0."""
    start_offset = frame_height / 3
    return int(round(start_offset * (1 - ease_out(t / slide_time))))


def scroll_y(t, duration, frame_height, text_height):
    """Координата верха текста для бегущих титров.

    В начале текст стоит сразу под кадром, в конце — уходит за верх кадра.
    """
    part = clamp(t / duration) if duration > 0 else 1.0
    start = frame_height
    end = -text_height
    return int(round(start + (end - start) * part))
