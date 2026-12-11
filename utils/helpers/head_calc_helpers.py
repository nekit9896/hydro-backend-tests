"""Хелперы расчета напора и снапшотов тегов для сценариев.

Формула расчета напора (гидростатический столб):

    Head = (Press / Ro) * 101970 + Height

где Press - давление, МПа; Ro - плотность, кг/м3; Height - высотная отметка, м.
Если плотность отсутствует или ниже минимальной (500 кг/м3), берется 500.
Для дельта-напоров (плановые отклонения) Height = 0.
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from sdku_test_tools.clients.ws_client import HotlinkClient

from constants.head_calc import (
    ABS_TOLERANCE_M,
    ATTR_HEAD,
    ATTR_HEAD_DELTA_SCHEDULE_MAX,
    ATTR_HEAD_DELTA_SCHEDULE_MIN,
    ATTR_HEAD_DELTA_SCHEDULE_RANGE_MAX,
    ATTR_HEAD_DELTA_SCHEDULE_RANGE_MIN,
    ATTR_HEIGHT,
    ATTR_PRESS,
    ATTR_PRESS_DELTA_SCHEDULE_MAX,
    ATTR_PRESS_DELTA_SCHEDULE_MIN,
    ATTR_PRESS_DELTA_SCHEDULE_RANGE_MAX,
    ATTR_PRESS_DELTA_SCHEDULE_RANGE_MIN,
    ATTR_RO,
    ATTR_RO_SCHEDULE,
    HEAD_COEFF,
    MIN_DENSITY,
)


def expected_head(press: Optional[float], ro: Optional[float], height: Optional[float]) -> Optional[float]:
    """Ожидаемый напор по формуле с подменой плотности на минимальную."""
    if press is None:
        return None
    density = MIN_DENSITY if ro is None or ro < MIN_DENSITY else ro
    return (press / density) * HEAD_COEFF + (height or 0.0)


def expected_delta_head(delta_press: Optional[float], ro: Optional[float]) -> Optional[float]:
    """Ожидаемый дельта-напор (height = 0) с подменой плотности на минимальную."""
    if delta_press is None:
        return None
    density = MIN_DENSITY if ro is None or ro < MIN_DENSITY else ro
    return (delta_press / density) * HEAD_COEFF


def is_head_close(actual: Optional[float], expected: Optional[float]) -> bool:
    """Признак совпадения напоров с учетом допуска сравнения."""
    if actual is None or expected is None:
        return False
    return abs(actual - expected) <= ABS_TOLERANCE_M


class TagStateRegistry:
    """Реестр снапшотов тегов для восстановления состояния после теста."""

    def __init__(self) -> None:
        self._snapshots: Dict[str, Dict[str, Any]] = {}

    def register(self, test_key: str, snapshot: Dict[str, Dict[str, Any]]) -> None:
        """Сохраняет снапшот тегов теста для последующего восстановления."""
        self._snapshots[test_key] = snapshot

    def take(self, test_key: str) -> Optional[Dict[str, Dict[str, Any]]]:
        """Возвращает и удаляет снапшот тегов теста."""
        return self._snapshots.pop(test_key, None)

    def clear(self) -> None:
        """Очищает реестр."""
        self._snapshots.clear()


# Глобальный реестр снапшотов: сценарий регистрирует, conftest восстанавливает.
TAG_STATE_REGISTRY = TagStateRegistry()


def take_snapshot(hotlink: HotlinkClient, tags: List[str]) -> Dict[str, Dict[str, Any]]:
    """Снимает слепок значений тегов (подписка и чтение текущих значений)."""
    hotlink.subscribe(tags)
    snapshot: Dict[str, Dict[str, Any]] = {}
    for tag in tags:
        snapshot[tag] = hotlink.tag_get([tag])
    return snapshot


def restore_snapshot(hotlink: HotlinkClient, snapshot: Dict[str, Dict[str, Any]]) -> None:
    """Восстанавливает значения тегов из снапшота."""
    items = []
    for tag, data in snapshot.items():
        value = data.get("value") if isinstance(data, dict) else None
        invalid = bool(data.get("invalid")) if isinstance(data, dict) else False
        items.append({"tag": tag, "data": {"value": value, "invalid": invalid}})
    if items:
        hotlink.tag_set(items)


def tag(object_tag: str, attr: str) -> str:
    """Собирает полный тег атрибута из тега объекта и пути атрибута."""
    return object_tag + attr


def head_tags(object_tag: str) -> list:
    """Теги проверки расчета напора точки измерения."""
    return [
        tag(object_tag, ATTR_PRESS),
        tag(object_tag, ATTR_RO),
        tag(object_tag, ATTR_HEIGHT),
        tag(object_tag, ATTR_HEAD),
    ]


def delta_schedule_tags(object_tag: str) -> list:
    """Теги проверки плановых отклонений напора."""
    delta_attrs = [
        ATTR_PRESS_DELTA_SCHEDULE_MAX,
        ATTR_PRESS_DELTA_SCHEDULE_MIN,
        ATTR_PRESS_DELTA_SCHEDULE_RANGE_MAX,
        ATTR_PRESS_DELTA_SCHEDULE_RANGE_MIN,
    ]
    head_attrs = [
        ATTR_HEAD_DELTA_SCHEDULE_MAX,
        ATTR_HEAD_DELTA_SCHEDULE_MIN,
        ATTR_HEAD_DELTA_SCHEDULE_RANGE_MAX,
        ATTR_HEAD_DELTA_SCHEDULE_RANGE_MIN,
    ]
    return [tag(object_tag, a) for a in delta_attrs + head_attrs + [ATTR_RO, ATTR_RO_SCHEDULE]]
