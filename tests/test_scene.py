"""Тесты модели данных."""

from core.scene import Project, Scene, Style


def test_default_scene_is_valid():
    assert Scene().validate() == []


def test_empty_text_is_error():
    assert Scene(text="   ").validate()


def test_bad_effect_and_duration():
    errors = Scene(effect="explode", duration=0.1).validate()
    assert len(errors) == 2


def test_bad_color():
    assert Style(bg_color="red").validate()


def test_scene_at():
    project = Project(scenes=[Scene(duration=2), Scene(text="Второй", duration=3)])
    assert project.total_duration() == 5
    scene, local_t = project.scene_at(3)
    assert scene.text == "Второй" and local_t == 1
    scene, local_t = project.scene_at(100)
    assert scene.text == "Второй" and local_t == 3


def test_empty_project_invalid():
    assert "В проекте нет ни одной сцены" in Project().validate()


def test_dict_round_trip():
    project = Project(scenes=[Scene("Привет", "scroll", 4)])
    copy = Project.from_dict(project.to_dict())
    assert copy == project


def test_pause_can_be_empty():
    assert Scene(text="", effect="pause").validate() == []
    assert Scene(text="", effect="fade").validate()


def test_bad_position():
    assert Scene(position="left").validate()


def test_scene_starts_and_format():
    from core.scene import format_time
    project = Project(scenes=[Scene(duration=2), Scene(duration=4), Scene(duration=65)])
    assert project.scene_starts() == [0, 2, 6]
    assert format_time(65) == "1:05"
    assert format_time(2.5) == "0:02.5"


def test_wrong_field_types_are_reported():
    assert "Поле duration" in Scene(duration="5").validate()[0]
    assert "Поле bg_color" in Style(bg_color=None).validate()[0]
