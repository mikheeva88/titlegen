"""Модель данных генератора титров: сцена, оформление и проект."""

import re
from dataclasses import dataclass, field, asdict

# Доступные эффекты: внутреннее имя -> название для интерфейса
EFFECTS = {
    "none": "Без эффекта",
    "fade": "Плавное появление",
    "typewriter": "Печатная машинка",
    "slide": "Выезд снизу",
    "scroll": "Бегущие титры",
    "pause": "Пауза (пусто)",
}

# Положение текста в кадре: внутреннее имя -> название для интерфейса
POSITIONS = {
    "center": "По центру",
    "bottom": "Внизу",
}

# Доступные разрешения видео
RESOLUTIONS = {
    "848x480 (SD)": (848, 480),   # ширина кратна 8 — ffmpeg не растягивает кадр
    "1280x720 (HD)": (1280, 720),
    "1920x1080 (Full HD)": (1920, 1080),
}

# Частота кадров
FPS_VALUES = (24, 25, 30)

# Шрифты: название -> имя файла (стандартные шрифты Windows)
FONTS = {
    "Arial": "arial.ttf",
    "Times New Roman": "times.ttf",
    "Verdana": "verdana.ttf",
    "Georgia": "georgia.ttf",
    "Courier New": "cour.ttf",
}

MIN_DURATION = 0.5
MAX_DURATION = 120.0
COLOR_RE = re.compile(r"^#[0-9A-Fa-f]{6}$")


def type_errors(obj, text_fields, number_fields):
    """Проверяет типы полей до их обработки и называет неверное поле."""
    errors = []
    for name in text_fields:
        if not isinstance(getattr(obj, name), str):
            errors.append(f"Поле {name} должно быть строкой")
    for name in number_fields:
        value = getattr(obj, name)
        # bool в Python — тоже int, поэтому отсекаем его отдельно
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            errors.append(f"Поле {name} должно быть числом")
    return errors


@dataclass
class Scene:
    """Один титр: текст, эффект и длительность в секундах."""
    text: str = "Новый титр"
    effect: str = "fade"
    duration: float = 3.0
    position: str = "center"

    def validate(self):
        """Возвращает список ошибок (пустой, если всё верно)."""
        errors = type_errors(self, ("text", "effect", "position"), ("duration",))
        if errors:
            return errors
        if not self.text.strip() and self.effect != "pause":
            errors.append("Текст титра не может быть пустым")
        if self.position not in POSITIONS:
            errors.append(f"Неизвестное положение текста: {self.position}")
        if self.effect not in EFFECTS:
            errors.append(f"Неизвестный эффект: {self.effect}")
        if not (MIN_DURATION <= self.duration <= MAX_DURATION):
            errors.append(
                f"Длительность должна быть от {MIN_DURATION} до {MAX_DURATION} с")
        return errors

    def title(self):
        """Короткая подпись сцены для списка в окне."""
        if self.effect == "pause":
            return "Пауза"
        first_line = self.text.strip().splitlines()[0] if self.text.strip() else "(пусто)"
        first_line = first_line.lstrip("#").strip()
        if len(first_line) > 25:
            first_line = first_line[:25] + "…"
        return f"{EFFECTS.get(self.effect, '?')}: {first_line}"


@dataclass
class Style:
    """Общее оформление видео."""
    width: int = 1280
    height: int = 720
    fps: int = 25
    bg_color: str = "#000000"
    text_color: str = "#FFFFFF"
    font_name: str = "Arial"
    font_size: int = 60
    bg_image: str = ""          # путь к картинке фона (необязательно)

    def validate(self):
        errors = type_errors(self, ("bg_color", "text_color", "font_name", "bg_image"),
                             ("width", "height", "fps", "font_size"))
        if errors:
            return errors
        if (self.width, self.height) not in RESOLUTIONS.values():
            errors.append(f"Неподдерживаемое разрешение {self.width}x{self.height}")
        if self.fps not in FPS_VALUES:
            errors.append(f"Неподдерживаемая частота кадров: {self.fps}")
        for name, value in (("фона", self.bg_color), ("текста", self.text_color)):
            if not COLOR_RE.match(value):
                errors.append(f"Неверный цвет {name}: {value}")
        if not (10 <= self.font_size <= 200):
            errors.append("Размер шрифта должен быть от 10 до 200")
        return errors


@dataclass
class Project:
    """Проект титров: оформление и список сцен по порядку."""
    style: Style = field(default_factory=Style)
    scenes: list = field(default_factory=list)

    def total_duration(self):
        return sum(scene.duration for scene in self.scenes)

    def scene_starts(self):
        """Время начала каждой сцены в секундах: [0, d1, d1 + d2, ...]."""
        starts = []
        start = 0.0
        for scene in self.scenes:
            starts.append(start)
            start += scene.duration
        return starts

    def scene_at(self, t):
        """Находит сцену, которая идёт в момент t.

        Возвращает (сцена, время от начала сцены) или (None, 0),
        если сцен нет.
        """
        if not self.scenes:
            return None, 0.0
        start = 0.0
        for scene in self.scenes:
            if t < start + scene.duration:
                return scene, max(0.0, t - start)
            start += scene.duration
        last = self.scenes[-1]
        return last, last.duration   # после конца — последний кадр

    def validate(self):
        errors = self.style.validate()
        if not self.scenes:
            errors.append("В проекте нет ни одной сцены")
        for number, scene in enumerate(self.scenes, start=1):
            for error in scene.validate():
                errors.append(f"Сцена {number}: {error}")
        return errors

    def to_dict(self):
        return {
            "style": asdict(self.style),
            "scenes": [asdict(scene) for scene in self.scenes],
        }

    @classmethod
    def from_dict(cls, data):
        style = Style(**data.get("style", {}))
        scenes = [Scene(**item) for item in data.get("scenes", [])]
        return cls(style=style, scenes=scenes)


def format_time(seconds):
    """Время для списка сцен: 65 -> «1:05», 2.5 -> «0:02.5»."""
    minutes = int(seconds // 60)
    rest = seconds - minutes * 60
    if abs(rest - round(rest)) < 0.05:
        return f"{minutes}:{int(round(rest)):02d}"
    return f"{minutes}:{rest:04.1f}"
