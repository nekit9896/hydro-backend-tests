"""Чистый разбор и проверка ответов при загрузке конфигурации стенда по умолчанию."""

from __future__ import annotations

import json
from typing import Any, List, Mapping, Optional

from constants import stand_config as stand_config_const


def decode_json_body(body: bytes, *, source: str) -> Any:
    """Декодирует непустое UTF-8 JSON-тело ответа; ошибки - ValueError с понятным текстом."""
    if not body:
        raise ValueError(f"{source}: получено пустое тело ответа")
    try:
        text = body.decode("utf-8")
    except UnicodeDecodeError as error:
        raise ValueError(f"{source}: тело ответа не является корректным UTF-8") from error
    try:
        return json.loads(text)
    except json.JSONDecodeError as error:
        raise ValueError(f"{source}: тело ответа не является корректным JSON ({error.msg})") from error


def default_tag_values_filename(project_name: str) -> str:
    """Формирует имя файла дефолтных значений тегов из имени проекта в нижнем регистре."""
    return f"{project_name.strip().lower()}{stand_config_const.TAG_VALUES_FILENAME_SUFFIX}"


def select_attachment_id(payload: Any, *, expected_filename: str, case_id: int) -> Any:
    """Возвращает id вложения с ожидаемым именем файла из ответа TestOps.

    Вложения с другими именами игнорируются. Отсутствие файла с ожидаемым
    именем или несколько таких файлов - ValueError.
    """
    if not isinstance(payload, Mapping):
        raise ValueError("TestOps: ответ со списком вложений должен быть JSON-объектом с полем items")
    items = payload.get("items")
    if not isinstance(items, list):
        raise ValueError("TestOps: в ответе отсутствует JSON-массив items со вложениями тест-кейса")
    if not all(isinstance(item, Mapping) for item in items):
        raise ValueError("TestOps: описание вложения должно быть JSON-объектом")
    matches = [item for item in items if item.get("original_filename") == expected_filename]
    if not matches:
        raise ValueError(
            f"TestOps: к тест-кейсу {case_id} не прикреплён обязательный файл дефолтных значений "
            f"{expected_filename}"
        )
    if len(matches) > 1:
        raise ValueError(
            f"TestOps: к тест-кейсу {case_id} прикреплено несколько файлов дефолтных значений "
            f"{expected_filename} ({len(matches)} шт.); ожидается ровно один"
        )
    (attachment,) = matches
    attachment_id = attachment.get("id")
    if isinstance(attachment_id, bool) or not isinstance(attachment_id, (int, str)):
        raise ValueError("TestOps: поле id вложения должно быть строкой или числом")
    if isinstance(attachment_id, str) and not attachment_id.strip():
        raise ValueError("TestOps: поле id вложения не должно быть пустым")
    return attachment_id


def validate_default_config_records(payload: Any) -> List[Any]:
    """Проверяет, что скачанный файл дефолтных значений - непустой массив записей с tagName и value."""
    if not isinstance(payload, list):
        raise ValueError("Файл дефолтных значений: ожидается JSON-массив записей тегов")
    if not payload:
        raise ValueError("Файл дефолтных значений: массив записей тегов пуст")
    for position, record in enumerate(payload, start=1):
        _validate_config_record(record, position)
    return payload


def _validate_config_record(record: Any, position: int) -> None:
    """Проверяет одну запись: объект с непустым tagName и присутствующим value."""
    if not isinstance(record, Mapping):
        raise ValueError(f"Файл дефолтных значений: запись {position} должна быть JSON-объектом")
    tag_name = record.get("tagName")
    if not isinstance(tag_name, str) or not tag_name.strip():
        raise ValueError(f"Файл дефолтных значений: запись {position} не содержит непустого строкового поля tagName")
    if "value" not in record:
        raise ValueError(f"Файл дефолтных значений: запись {position} тега {tag_name!r} не содержит поля value")


def find_project_id(payload: Any, project_name: str) -> Any:
    """Находит id проекта по имени в JSON-ответе data-manager произвольной структуры."""
    if not isinstance(payload, (Mapping, list)):
        raise ValueError("data-manager: ответ со списком проектов должен быть JSON-объектом или массивом")
    project = _find_project(payload, project_name)
    if project is None:
        raise ValueError(f"data-manager: проект {project_name!r} не найден в ответе")
    project_id = project.get("id")
    if isinstance(project_id, bool) or not isinstance(project_id, (int, str)):
        raise ValueError(f"data-manager: у проекта {project_name!r} отсутствует корректный id")
    if isinstance(project_id, str) and not project_id.strip():
        raise ValueError(f"data-manager: у проекта {project_name!r} отсутствует корректный id")
    return project_id


def _find_project(payload: Any, project_name: str) -> Optional[Mapping[str, Any]]:
    """Ищет в JSON-структуре объект проекта с заданным именем."""
    if isinstance(payload, Mapping):
        if payload.get("name") == project_name:
            return payload
        for value in payload.values():
            project = _find_project(value, project_name)
            if project is not None:
                return project
        return None
    if isinstance(payload, list):
        for item in payload:
            project = _find_project(item, project_name)
            if project is not None:
                return project
    return None


def validate_upload_messages(payload: Any) -> List[str]:
    """Проверяет, что ответ cspa-impexp - JSON-массив строковых сообщений."""
    if not isinstance(payload, list):
        raise ValueError("cspa-impexp: ответ на загрузку значений тегов должен быть JSON-массивом")
    for position, message in enumerate(payload, start=1):
        if not isinstance(message, str):
            raise ValueError(f"cspa-impexp: сообщение ответа {position} должно быть строкой")
    return payload
