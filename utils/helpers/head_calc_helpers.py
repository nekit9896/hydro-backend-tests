"""Хелперы расчета напора: формулы, теги, снапшоты значений, ожидания пересчета."""

from __future__ import annotations

from typing import Any, Dict, Iterable, List, Optional, Tuple

from sdku_test_tools.clients.ws_client import HotlinkClient
from sdku_test_tools.utils.errors import WaitTimeoutError
from sdku_test_tools.utils.records import TagValue

from configs.base import Action, ImitateTimeline, WriteTag
from constants import head_calc as head_calc_const
from models.head_calc import DeltaScheduleCheck, HeadDeltaScheduleCase, RecalcCheck, RecalcStep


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


def result_tags(case: Any) -> List[str]:
    """Теги-результаты расчета: куда алгоритм пишет пересчеты."""
    if isinstance(case, HeadDeltaScheduleCase):
        attrs = head_calc_const.DELTA_SCHEDULE_HEAD_ATTRS
    else:
        attrs = (head_calc_const.ATTR_HEAD,)
    return [tag(case.object_tag, attr) for attr in attrs]


def watched_tags(case: Any) -> List[str]:
    """Все теги теста: результаты расчета, входы формулы и записываемые значения."""
    calc_inputs = [tag(case.object_tag, head_calc_const.ATTR_RO), tag(case.object_tag, head_calc_const.ATTR_HEIGHT)]
    seen: List[str] = []
    for item in result_tags(case) + calc_inputs + action_tags(case.actions):
        if item not in seen:
            seen.append(item)
    return seen


def snapshot_value(snapshot: Dict[str, Optional[TagValue]], tag_name: str) -> Optional[float]:
    """Числовое значение тега из слепка; отсутствие записи или значения дают None."""
    record = snapshot.get(tag_name)
    return as_float(record.value if record is not None else None)


def action_title(action: Action, object_tag: str) -> str:
    """Название записываемого атрибута для текстов шагов отчета."""
    attr = _attr_path(action, object_tag)
    return head_calc_const.ATTR_TITLES.get(attr, attr)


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


def execute_action(hotlink: HotlinkClient, action: Action) -> None:
    """Выполняет действие теста: записывает значение тега."""
    if not isinstance(action, WriteTag):
        raise TypeError(f"Запись действия {type(action).__name__} через hotlink не поддерживается")
    hotlink.tag_set([{"tag": action.tag, "data": {"value": action.value, "invalid": action.invalid}}])


def wait_recalc_value(
    hotlink: HotlinkClient,
    tag_name: str,
    *,
    timeout_s: Optional[float] = None,
) -> Optional[TagValue]:
    """Ждет первое новое значение тега после границы ожидания; не приходит за таймаут - None.

    Границу ставит mark_wait_start перед записью теста: слепок подписки и
    значения до записи пересчетами не считаются.
    """
    try:
        return hotlink.wait_value(tag_name, timeout_s=timeout_s)
    except WaitTimeoutError:
        return None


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


def schedule_density(ro_schedule: Optional[float], ro: Optional[float]) -> float:
    """Плотность для расчета плановых отклонений: плановая, иначе фактическая, иначе минимальная."""
    return calc_density(ro_schedule if ro_schedule is not None else ro)


def head_recalc_steps(case: Any, case_context: Any) -> Tuple[RecalcStep, ...]:
    """Ожидания пересчетов напора: промежуточный расчет после каждой записи и итоговый.

    После записи каждого входа алгоритм пересчитывает напор от новых входных
    значений. Входы, которые тест еще не записал, берутся из значений стенда до
    теста. Ожидание итогового пересчета строится от записанных тестом значений.
    """
    press = case_context.press_before
    ro = case_context.ro_before
    height_correction = case_context.height_correction_before
    manual = case.manual

    intermediate_expected_steps: List[RecalcStep] = []
    total = len(case.actions)
    last_action: Optional[WriteTag] = None
    for position, action in enumerate(case.actions, start=1):
        last_action = action
        action_attr = _attr_path(action, case.object_tag)
        if action_attr == head_calc_const.ATTR_PRESS:
            press = None if action.invalid else as_float(action.value)
        elif action_attr == head_calc_const.ATTR_RO:
            ro = None if action.invalid else as_float(action.value)
        elif action_attr == head_calc_const.ATTR_MANUAL:
            manual = False if action.invalid else bool(action.value)
        elif action_attr == head_calc_const.ATTR_HEIGHT_CORRECTION:
            height_correction = None if action.invalid else as_float(action.value)

        if position == total:
            continue

        height = height_correction if manual else case_context.height_before
        intermediate_expected_head = None if press is None or height is None else expected_head(press, ro, height)
        intermediate_check = _head_check(
            object_tag=case.object_tag,
            action=action,
            press=press,
            density=calc_density(ro),
            height=height,
            expected_value=intermediate_expected_head,
            final=False,
        )
        intermediate_expected_steps.append(RecalcStep(action=action, checks=(intermediate_check,)))

    if last_action is None:
        raise ValueError(f"Конфиг {case.config_name} не задает действий - ожидания пересчетов не построены")

    # Итоговое ожидание строится от значений, записанных действием теста.
    ro_for_calc = case.ro if case.ro is not None else case_context.ro_before
    height_for_calc = case_context.height_before
    if case.manual and case.height_correction is not None:
        height_for_calc = case.height_correction
    final_expected_head = expected_head(case.press, ro_for_calc, height_for_calc)
    if not case.expected_head_invalid and final_expected_head is None:
        raise ValueError(f"Конфиг {case.config_name} не задает записываемое давление - ожидаемый расчет не выполнен")

    final_check = _head_check(
        object_tag=case.object_tag,
        action=last_action,
        press=case.press,
        density=calc_density(ro_for_calc),
        height=height_for_calc,
        expected_value=final_expected_head,
        final=True,
        expected_invalid=case.expected_head_invalid,
    )
    return tuple(intermediate_expected_steps) + (RecalcStep(action=last_action, checks=(final_check,)),)


def delta_recalc_steps(
    case: Any,
    case_context: Any,
    checks: Tuple[DeltaScheduleCheck, ...],
) -> Tuple[RecalcStep, ...]:
    """Ожидания пересчетов плановых отклонений напора: промежуточные и итоговые.

    Запись каждого входа пересчитывает все плановые отклонения напора. Входы,
    которые тест еще не записал, берутся из значений стенда до теста.
    """
    press_deltas: Dict[str, Optional[float]] = {
        item.press_attr: snapshot_value(case_context.snapshot_before, tag(case.object_tag, item.press_attr))
        for item in checks
    }
    ro_schedule = snapshot_value(case_context.snapshot_before, tag(case.object_tag, head_calc_const.ATTR_RO_SCHEDULE))
    ro = case_context.ro_before

    intermediate_expected_steps: List[RecalcStep] = []
    total = len(case.actions)
    last_action: Optional[WriteTag] = None
    for position, action in enumerate(case.actions, start=1):
        last_action = action
        action_attr = _attr_path(action, case.object_tag)
        if action_attr in head_calc_const.DELTA_SCHEDULE_PRESS_ATTRS:
            press_deltas[action_attr] = None if action.invalid else as_float(action.value)
        elif action_attr == head_calc_const.ATTR_RO_SCHEDULE:
            ro_schedule = None if action.invalid else as_float(action.value)

        if position == total:
            continue

        density = schedule_density(ro_schedule, ro)
        intermediate_checks: List[RecalcCheck] = []
        for item in checks:
            press_delta = press_deltas[item.press_attr]
            intermediate_expected = None if press_delta is None else expected_delta_head(press_delta, density)
            intermediate_checks.append(
                _delta_check(
                    item=item,
                    object_tag=case.object_tag,
                    action=action,
                    press_delta=press_delta,
                    density=density,
                    expected_value=intermediate_expected,
                    final=False,
                )
            )
        intermediate_expected_steps.append(RecalcStep(action=action, checks=tuple(intermediate_checks)))

    if last_action is None:
        raise ValueError(f"Конфиг {case.config_name} не задает действий - ожидания пересчетов не построены")

    # Итоговое ожидание строится от значений, записанных действием теста.
    density_for_calc = case.ro_schedule if case.ro_schedule is not None else case_context.ro_before
    final_checks: List[RecalcCheck] = []
    for item in checks:
        final_expected = expected_delta_head(item.press_delta, density_for_calc)
        if final_expected is None:
            raise ValueError(
                f"Конфиг {case.config_name} не задает отклонение давления {item.press_attr} - "
                f"ожидаемое отклонение {item.head_attr} не рассчитано"
            )
        final_checks.append(
            _delta_check(
                item=item,
                object_tag=case.object_tag,
                action=last_action,
                press_delta=item.press_delta,
                density=calc_density(density_for_calc),
                expected_value=final_expected,
                final=True,
            )
        )
    return tuple(intermediate_expected_steps) + (RecalcStep(action=last_action, checks=tuple(final_checks)),)


def _head_check(
    *,
    object_tag: str,
    action: WriteTag,
    press: Optional[float],
    density: float,
    height: Optional[float],
    expected_value: Optional[float],
    final: bool,
    expected_invalid: bool = False,
) -> RecalcCheck:
    """Ожидание пересчета расчетного напора: текст шага проверки и формула для отчета."""
    title = action_title(action, object_tag)
    if expected_invalid:
        check_step = "Расчетный напор должен стать невалидным"
        state_check_step = "Состояние расчетного напора должно быть получено"
        if not final:
            check_step = f"Промежуточный расчет напора после записи {title} должен стать невалидным"
            state_check_step = f"Состояние промежуточного расчетного напора после записи {title} должно быть получено"
        calc_text = f"Head = невалидный: вход расчета недоступен (Press = {press}, Height = {height})"
    else:
        check_step = "Расчетный напор должен совпадать с формулой от значений стенда"
        state_check_step = "Расчетный напор должен быть рассчитан"
        if not final:
            check_step = f"Промежуточный расчет напора после записи {title} должен совпадать с формулой"
            state_check_step = f"Промежуточный расчет напора после записи {title} должен быть рассчитан"
        calc_text = f"Head = ({press} / {density}) * {head_calc_const.HEAD_COEFF} + {height} = {expected_value}"
    return RecalcCheck(
        check_step=check_step,
        state_check_step=state_check_step,
        field_name="Head.invalid" if expected_invalid else "Head",
        tag=tag(object_tag, head_calc_const.ATTR_HEAD),
        expected_value=None if expected_invalid else expected_value,
        expected_invalid=expected_invalid,
        calc_text=calc_text,
    )


def _delta_check(
    *,
    item: DeltaScheduleCheck,
    object_tag: str,
    action: WriteTag,
    press_delta: Optional[float],
    density: float,
    expected_value: Optional[float],
    final: bool,
    expected_invalid: bool = False,
) -> RecalcCheck:
    """Ожидание пересчета планового отклонения напора: текст шага проверки и формула для отчета."""
    title = action_title(action, object_tag)
    if expected_invalid:
        check_step = f"Промежуточный расчет {item.head_attr} после записи {title} должен стать невалидным"
        state_check_step = f"Состояние промежуточного расчета {item.head_attr} должно быть получено"
        calc_text = f"{item.head_attr} = невалидный: отклонение давления недоступно (PressDelta = {press_delta})"
    else:
        check_step = item.check_step
        state_check_step = "Расчетное отклонение напора должно быть рассчитано"
        if not final:
            check_step = f"Промежуточный расчет {item.head_attr} после записи {title} должен совпадать с формулой"
            state_check_step = f"Промежуточный расчет {item.head_attr} после записи {title} должен быть рассчитан"
        calc_text = f"{item.head_attr} = ({press_delta} / {density}) * {head_calc_const.HEAD_COEFF} = {expected_value}"
    return RecalcCheck(
        check_step=check_step,
        state_check_step=state_check_step,
        field_name=item.head_attr,
        tag=tag(object_tag, item.head_attr),
        expected_value=None if expected_invalid else expected_value,
        expected_invalid=expected_invalid,
        calc_text=calc_text,
    )


def _attr_path(action: Action, object_tag: str) -> str:
    """Путь атрибута записи относительно тега объекта."""
    full_tag = _action_tag(action)
    return full_tag[len(object_tag) :] if full_tag.startswith(object_tag) else full_tag
