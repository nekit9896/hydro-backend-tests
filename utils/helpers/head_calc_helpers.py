"""Хелперы расчета напора: формулы, теги, снапшоты значений."""

from __future__ import annotations

from typing import Any, Dict, Iterable, List, Optional, Tuple

from sdku_test_tools.clients.ws_client import HotlinkClient

from configs.base import WriteTag
from constants.head_calc import (
    ABS_TOLERANCE_M,
    ATTR_HEIGHT,
    ATTR_RO,
    HEAD_COEFF,
    MIN_DENSITY,
)


def tag(object_tag: str, attr: str) -> str:
    """Собирает полный тег атрибута из тега объекта и пути атрибута."""
    return object_tag + attr


def calc_input_tags(object_tag: str) -> List[str]:
    """Теги входных значений формулы напора: плотность и высотная отметка."""
    return [tag(object_tag, ATTR_RO), tag(object_tag, ATTR_HEIGHT)]


def action_tags(actions: Iterable[WriteTag]) -> List[str]:
    """Теги, которые записываются действиями теста."""
    return [action.tag for action in actions]


def watched_tags(object_tag: str, actions: Iterable[WriteTag]) -> List[str]:
    """Все теги теста: входы формулы и записываемые значения."""
    seen: List[str] = []
    for item in calc_input_tags(object_tag) + action_tags(actions):
        if item not in seen:
            seen.append(item)
    return seen


def expected_head(press: Optional[float], ro: Optional[float], height: Optional[float]) -> Optional[float]:
    """Ожидаемый напор по формуле с подменой плотности на минимальную."""
    if press is None:
        return None
    density = MIN_DENSITY if ro is None or ro < MIN_DENSITY else ro
    return (press / density) * HEAD_COEFF + (height or 0.0)


def expected_delta_head(delta_press: Optional[float], ro: Optional[float]) -> Optional[float]:
    """Ожидаемый плановый отклонение напора (без высотной отметки)."""
    if delta_press is None:
        return None
    density = MIN_DENSITY if ro is None or ro < MIN_DENSITY else ro
    return (delta_press / density) * HEAD_COEFF


def is_head_close(actual: Optional[float], expected: Optional[float]) -> bool:
    """Признак совпадения напоров с учетом допуска сравнения."""
    if actual is None or expected is None:
        return False
    return abs(actual - expected) <= ABS_TOLERANCE_M


def take_snapshot(hotlink: HotlinkClient, tags: List[str]) -> Dict[str, Dict[str, Any]]:
    """Снимает слепок значений тегов (подписка и чтение текущих значений)."""
    hotlink.subscribe(tags)
    snapshot: Dict[str, Dict[str, Any]] = {}
    for item in tags:
        snapshot[item] = hotlink.tag_get([item])
    return snapshot


def restore_snapshot(hotlink: HotlinkClient, snapshot: Dict[str, Dict[str, Any]]) -> None:
    """Восстанавливает значения тегов из снапшота (откат тестовых действий)."""
    items = []
    for item, data in snapshot.items():
        value = data.get("value") if isinstance(data, dict) else None
        invalid = bool(data.get("invalid")) if isinstance(data, dict) else False
        items.append({"tag": item, "data": {"value": value, "invalid": invalid}})
    if items:
        hotlink.tag_set(items)


def execute_actions(hotlink: HotlinkClient, actions: Iterable[WriteTag]) -> None:
    """Выполняет действия теста: записывает значения тегов."""
    for action in actions:
        hotlink.tag_set([{"tag": action.tag, "data": {"value": action.value, "invalid": action.invalid}}])
