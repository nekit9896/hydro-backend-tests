"""Хелперы расчета напора: формулы, теги, снапшоты значений, ожидания пересчета."""

from __future__ import annotations

from typing import Any, Dict, Iterable, List, Optional

from sdku_test_tools.clients.ws_client import HotlinkClient
from sdku_test_tools.utils.errors import WaitTimeoutError
from sdku_test_tools.utils.records import TagValue

from configs.base import Action, ImitateTimeline, WriteTag
from constants import head_calc as head_calc_const


def tag(object_tag: str, attr: str) -> str:
    """Собирает полный тег атрибута из тега объекта и пути атрибута."""
    return object_tag + attr


def as_float(value: Any) -> Optional[float]:
    """Приводит значение со стенда к числу; отсутствие значения или иное дают None."""
    if value is None or isinstance(value, bool):
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def action_tags(actions: Iterable[Action]) -> List[str]:
    """Теги, которые записываются действиями теста."""
    return [_action_tag(action) for action in actions]


def watched_tags(object_tag: str, actions: Iterable[Action]) -> List[str]:
    """Все теги теста: входы формулы и записываемые значения."""
    calc_inputs = [tag(object_tag, head_calc_const.ATTR_RO), tag(object_tag, head_calc_const.ATTR_HEIGHT)]
    seen: List[str] = []
    for item in calc_inputs + action_tags(actions):
        if item not in seen:
            seen.append(item)
    return seen


def expected_head(press: Optional[float], ro: Optional[float], height: Optional[float]) -> Optional[float]:
    """Ожидаемый напор по формуле с подменой плотности на минимальную."""
    if press is None:
        return None
    density = calc_density(ro)
    return (press / density) * head_calc_const.HEAD_COEFF + (height or 0.0)


def expected_delta_head(delta_press: Optional[float], ro: Optional[float]) -> Optional[float]:
    """Ожидаемое плановое отклонение напора (без высотной отметки)."""
    if delta_press is None:
        return None
    density = calc_density(ro)
    return (delta_press / density) * head_calc_const.HEAD_COEFF


def is_head_close(actual: Any, expected: Optional[float]) -> bool:
    """Признак совпадения значения с ожидаемым с учетом допуска сравнения."""
    actual_float = as_float(actual)
    if actual_float is None or expected is None:
        return False
    return abs(actual_float - expected) <= head_calc_const.ABS_TOLERANCE_M


def execute_actions(hotlink: HotlinkClient, actions: Iterable[Action]) -> None:
    """Выполняет действия теста: записывает значения тегов."""
    for action in actions:
        if not isinstance(action, WriteTag):
            raise TypeError(f"Запись действия {type(action).__name__} через hotlink не поддерживается")
        hotlink.tag_set([{"tag": action.tag, "data": {"value": action.value, "invalid": action.invalid}}])


def wait_close_value(
    hotlink: HotlinkClient,
    tag_name: str,
    *,
    expected: Optional[float],
    timeout_s: Optional[float] = None,
) -> Optional[TagValue]:
    """Ждет значение тега, рассчитанное по ожидаемой формуле.

    Слепок подписки содержит значение до действия - оно не считается пересчетом.
    Если пересчет не пришел за отведенное время, возвращается текущее значение
    тега: проверка упадет с фактическим значением, а не ошибкой ожидания.
    """
    try:
        return hotlink.wait_value(
            tag_name,
            predicate=lambda record: expected is None or is_head_close(record.value, expected),
            timeout_s=timeout_s,
        )
    except WaitTimeoutError:
        return hotlink.last_value(tag_name)


def wait_invalid_value(
    hotlink: HotlinkClient,
    tag_name: str,
    *,
    timeout_s: Optional[float] = None,
) -> Optional[TagValue]:
    """Ждет невалидное значение тега (признак недостоверности в данных).

    При таймауте возвращается текущее значение тега: проверка упадет
    с фактическим значением, а не ошибкой ожидания.
    """
    try:
        return hotlink.wait_value(tag_name, predicate=lambda record: bool(record.invalid), timeout_s=timeout_s)
    except WaitTimeoutError:
        return hotlink.last_value(tag_name)


def take_snapshot(hotlink: HotlinkClient, tags: List[str]) -> Dict[str, Optional[TagValue]]:
    """Снимает слепок текущих значений тегов: подписка отдает снимок сервера по каждому тегу."""
    hotlink.subscribe(tags)
    return {item: hotlink.last_value(item) for item in tags}


def restore_snapshot(hotlink: HotlinkClient, snapshot: Dict[str, Optional[TagValue]]) -> None:
    """Восстанавливает значения тегов из слепка (откат тестовых действий)."""
    items = []
    for item, record in snapshot.items():
        value = record.value if record is not None else None
        invalid = bool(record.invalid) if record is not None else False
        items.append({"tag": item, "data": {"value": value, "invalid": invalid}})
    if items:
        hotlink.tag_set(items)


def format_snapshot_text(snapshot: Dict[str, Optional[TagValue]]) -> str:
    """Текстовое представление слепка значений для вложения в отчет."""
    lines = []
    for item, record in snapshot.items():
        value = record.value if record is not None else None
        invalid = record.invalid if record is not None else None
        lines.append(f"{item} = {value!r} (invalid={invalid})")
    return "\n".join(lines)


def _action_tag(action: Action) -> str:
    """Возвращает тег действия; действия без тега в проверках напора не поддерживаются."""
    if isinstance(action, (WriteTag, ImitateTimeline)):
        return action.tag
    raise TypeError(f"Действие {type(action).__name__} не имеет тега и не поддерживается в проверках напора")


def calc_density(ro: Optional[float]) -> float:
    """Плотность для расчета: при отсутствующей или слишком низкой берется минимальная."""
    if ro is None or ro < head_calc_const.MIN_DENSITY:
        return head_calc_const.MIN_DENSITY
    return ro
