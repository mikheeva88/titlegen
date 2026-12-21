"""Тесты сохранения и загрузки проектов."""

import pytest

from core.scene import Project, Scene
from core.storage import StorageError, list_templates, load_project, save_project


def test_save_and_load(tmp_path):
    project = Project(scenes=[Scene("Титр с кириллицей", "typewriter", 2.5)])
    path = tmp_path / "project.json"
    save_project(project, path)
    assert load_project(path) == project


def test_missing_file(tmp_path):
    with pytest.raises(StorageError):
        load_project(tmp_path / "nope.json")


def test_broken_json(tmp_path):
    path = tmp_path / "bad.json"
    path.write_text("{ это не json", encoding="utf-8")
    with pytest.raises(StorageError):
        load_project(path)


def test_invalid_scene_in_file(tmp_path):
    path = tmp_path / "bad_scene.json"
    path.write_text('{"scenes": [{"text": "", "effect": "fade", "duration": 3}]}',
                    encoding="utf-8")
    with pytest.raises(StorageError):
        load_project(path)


def test_templates_load():
    templates = list_templates()
    assert len(templates) >= 3
    for path in templates.values():
        load_project(path)


def test_null_text_names_field(tmp_path):
    path = tmp_path / "null_text.json"
    path.write_text('{"scenes": [{"text": null}]}', encoding="utf-8")
    with pytest.raises(StorageError, match="Поле text"):
        load_project(path)
