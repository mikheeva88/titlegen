"""Тесты функций анимации."""

from core import effects


def test_clamp():
    assert effects.clamp(-1) == 0
    assert effects.clamp(0.5) == 0.5
    assert effects.clamp(7) == 1


def test_fade_starts_and_ends_transparent():
    assert effects.fade_alpha(0, 3) == 0
    assert effects.fade_alpha(3, 3) == 0


def test_fade_full_in_middle():
    assert effects.fade_alpha(1.5, 3) == 1


def test_fade_short_scene():
    # сцена короче двух появлений: середина всё равно непрозрачна
    assert effects.fade_alpha(0.5, 1.0) == 1


def test_typewriter_grows():
    assert effects.typewriter_chars(0, 5, 10) == 0
    assert effects.typewriter_chars(1.5, 5, 10) == 5
    assert effects.typewriter_chars(4, 5, 10) == 10


def test_typewriter_empty_text():
    assert effects.typewriter_chars(1, 5, 0) == 0


def test_slide_ends_at_zero():
    assert effects.slide_offset(0, 720) == 240
    assert effects.slide_offset(5, 720) == 0


def test_scroll_moves_up():
    assert effects.scroll_y(0, 10, 720, 1000) == 720
    assert effects.scroll_y(10, 10, 720, 1000) == -1000
    assert effects.scroll_y(5, 10, 720, 1000) < effects.scroll_y(2, 10, 720, 1000)
