"""Сохранение и загрузка проектов титров в формате JSON."""

import json
from pathlib import Path

from core.scene import Project

TEMPLATES_DIR = Path(__file__).resolve().parent.parent / "templates"


class StorageError(Exception):
    """Ошибка чтения или записи файла проекта."""


def save_project(project, path):
    data = project.to_dict()
    data["format"] = "titlegen-1"
    with open(path, "w", encoding="utf-8") as file:
        json.dump(data, file, ensure_ascii=False, indent=2)


def load_project(path):
    """Читает проект из JSON. При ошибке вызывает StorageError."""
    try:
        with open(path, encoding="utf-8") as file:
            data = json.load(file)
    except FileNotFoundError:
        raise StorageError(f"Файл не найден: {path}")
    except json.JSONDecodeError as error:
        raise StorageError(f"Файл повреждён (строка {error.lineno}): {path}")
    if not isinstance(data, dict) or "scenes" not in data:
        raise StorageError("Это не файл проекта титров")
    try:
        project = Project.from_dict(data)
    except TypeError as error:
        raise StorageError(f"Неверная структура файла: {error}")
    errors = project.validate()
    if errors:
        raise StorageError("Ошибки в проекте:\n" + "\n".join(errors))
    return project


def list_templates(folder=TEMPLATES_DIR):
    """Шаблоны из папки templates: {название: путь к файлу}."""
    templates = {}
    for path in sorted(Path(folder).glob("*.json")):
        try:
            with open(path, encoding="utf-8") as file:
                name = json.load(file).get("name", path.stem)
        except (OSError, json.JSONDecodeError):
            continue
        templates[name] = path
    return templates
