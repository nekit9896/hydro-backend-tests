"""Хелперы расчета напора: формулы, теги, снапшоты значений, ожидания пересчета."""

from __future__ import annotations

import math
from dataclasses import replace
from typing import Any, Dict, Iterable, List, Optional, Tuple

from sdku_test_tools.clients.ws_client import HotlinkClient
from sdku_test_tools.utils.errors import SdkuToolsError, WaitTimeoutError
from sdku_test_tools.utils.records import TagValue, normalize_value

from configs.base import Action, ImitateTimeline, WriteTag
from constants import head_calc as head_calc_const
from models.head_calc import (
    DeltaInputs,
    DeltaScheduleCheck,
    HeadCalcCase,
    HeadDeltaScheduleCase,
    HeadInputs,
    RecalcCheck,
    RecalcStep,
    WriteConfirmation,
)
from utils.helpers.asserts import StepCheck


def tag(object_tag: str, attr: str) -> str:
    """Собирает полный тег атрибута из тега объекта и пути атрибута."""
    return object_tag + attr


def as_float(value: Any) -> Optional[float]:
    """Приводит значение со стенда к конечному числу; отсутствие, мусор, NaN и бесконечность дают None."""
    if value is None or isinstance(value, bool):
        return None
    try:
        number = float(value)
    except (TypeError, ValueError, OverflowError):
        return None
    if not math.isfinite(number):
        return None
    return number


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
    """Конечное число тега из слепка; отсутствие записи, invalid или нечисловое значение дают None."""
    record = snapshot.get(tag_name)
    if record is None or record.invalid:
        return None
    return as_float(record.value)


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


def write_action(hotlink: HotlinkClient, action: Action, *, timeout_s: Optional[float] = None) -> WriteConfirmation:
    """Записывает значение действия в hmi-backend и получает WS-эхо этого же тега.

    Границу ожидания mark_wait_start ставит перед вызовом. Ответ tag_set и первое
    новое значение тега после границы возвращаются фактом: отсутствие ответа,
    ошибка запроса или таймаут эха не прерывают тест.
    """
    if not isinstance(action, WriteTag):
        raise TypeError(f"Запись действия {type(action).__name__} через hotlink не поддерживается")
    response: Any = None
    response_error: Optional[str] = None
    try:
        response = hotlink.tag_set([{"tag": action.tag, "data": {"value": action.value, "invalid": action.invalid}}])
    except SdkuToolsError as error:
        response_error = f"{type(error).__name__}: {error}"
    echo_record = wait_recalc_value(hotlink, action.tag, timeout_s=timeout_s)
    return WriteConfirmation(response=response, response_error=response_error, echo_record=echo_record)


def write_confirmation_step(action: WriteTag, object_tag: str) -> str:
    """Текст промежуточной проверки записи значения атрибута через hmi-backend."""
    attribute = action_title(action, object_tag)
    if action.invalid:
        return (
            "Промежуточная проверка: После записи тестом нового значения hmi-backend "
            f"корректно отображает обновлённую запись {attribute} как невалидное значение"
        )
    return (
        "Промежуточная проверка: После записи тестом нового значения hmi-backend "
        f"корректно отображает обновлённую запись {attribute} = {action.value}"
    )


def check_write_confirmation(
    soft: List[str],
    *,
    action: WriteTag,
    object_tag: str,
    confirmation: WriteConfirmation,
    timeout_s: float,
) -> None:
    """Добавляет одну мягкую проверку подтверждения записи: ответ hmi-backend, WS-эхо и значение в общей сводке."""
    check_step = write_confirmation_step(action, object_tag)
    field_name = _attr_path(action, object_tag)
    expected_text = _write_expectation(action, field_name, timeout_s)
    actual_text, is_confirmed = _write_summary(action, field_name, confirmation, timeout_s)
    StepCheck(check_step, field_name, failures=soft).actual(is_confirmed).is_true_with_details(
        expected_text, actual_text
    )


def _write_expectation(action: WriteTag, field_name: str, timeout_s: float) -> str:
    """Ожидаемые условия подтверждения записи одним текстом для шага проверки."""
    parts = [
        "hmi-backend вернул успешный ответ на запись (CALL_ANSWER с message=true)",
        f"WS-эхо записи получено за {timeout_s} с",
    ]
    if action.invalid:
        parts.append("Запись должна отображаться как невалидное значение (invalid=True)")
        return "; ".join(parts)
    parts.append("Запись должна быть валидной (invalid=False)")
    parts.append(_write_value_expectation(action.value, field_name))
    return "; ".join(parts)


def _write_value_expectation(action_value: Any, field_name: str) -> str:
    """Ожидаемое сравнение WS-эха с записанным значением."""
    expected_number = None if isinstance(action_value, (bool, str)) else as_float(action_value)
    if expected_number is None:
        return f"{field_name} = {normalize_value(action_value)} после нормализации значения"
    return f"{field_name} = {expected_number} с допуском {head_calc_const.WRITE_CONFIRM_TOLERANCE}"


def _write_response_text(confirmation: WriteConfirmation) -> str:
    """Текст ответа на tag_set: успех, иное значение, ошибка запроса или отсутствие ответа."""
    if confirmation.response_error is not None:
        return f"Ошибка tag_set: {confirmation.response_error}"
    if confirmation.response is True:
        return "Ответ tag_set: True (успешно)"
    return f"Ответ tag_set: {confirmation.response!r} (успешный ответ не получен)"


def _write_summary(
    action: WriteTag,
    field_name: str,
    confirmation: WriteConfirmation,
    timeout_s: float,
) -> Tuple[str, bool]:
    """Фактическая сводка подтверждения записи и общий итог: выполнены ли все условия."""
    response_text = _write_response_text(confirmation)
    response_is_true = confirmation.response is True and confirmation.response_error is None
    echo_record = confirmation.echo_record
    if echo_record is None:
        unverified_text = "invalid и значение записи не проверены"
        summary = f"{response_text}; WS-эхо записи не пришло за {timeout_s} с; {unverified_text}"
        return summary, False

    if action.invalid:
        is_invalid = echo_record.invalid is True
        invalid_text = (
            f"invalid={echo_record.invalid!r}, запись отображается как невалидное значение"
            if is_invalid
            else f"invalid={echo_record.invalid!r}, запись не отображается как невалидное значение"
        )
        return f"{response_text}; WS-эхо записи получено; {invalid_text}", response_is_true and is_invalid

    invalid_is_false = echo_record.invalid is False
    value_text, value_matches = _write_value_summary(action.value, field_name, echo_record.value)
    summary = f"{response_text}; WS-эхо записи получено; invalid={echo_record.invalid!r}; {value_text}"
    return summary, response_is_true and invalid_is_false and value_matches


def _write_value_summary(action_value: Any, field_name: str, record_value: Any) -> Tuple[str, bool]:
    """Сводка сравнения WS-эха с записанным значением и итог сравнения."""
    expected_number = None if isinstance(action_value, (bool, str)) else as_float(action_value)
    if expected_number is None:
        expected_text = normalize_value(action_value)
        actual_text = normalize_value(record_value)
        matches = actual_text == expected_text
        status = "совпадает" if matches else "не совпадает"
        return (
            f"{field_name}: ожидалось {expected_text}, получено {actual_text} после нормализации - {status}",
            matches,
        )
    actual_number = as_float(record_value)
    tolerance = head_calc_const.WRITE_CONFIRM_TOLERANCE
    if actual_number is None:
        return (
            f"{field_name}: ожидалось {expected_number} с допуском {tolerance}, "
            f"получено {record_value!r} - не число, не совпадает",
            False,
        )
    matches = abs(actual_number - expected_number) <= tolerance
    status = "совпадает" if matches else "не совпадает"
    return (
        f"{field_name}: ожидалось {expected_number} с допуском {tolerance}, получено {actual_number} - {status}",
        matches,
    )


def target_check_step(check_step: str) -> str:
    """Добавляет префикс целевой проверки расчета к названию шага ровно один раз."""
    prefix = head_calc_const.TARGET_CHECK_PREFIX
    if check_step.startswith(prefix):
        return check_step
    return f"{prefix}{check_step}"


def expected_calc_text(case: HeadCalcCase | HeadDeltaScheduleCase, case_context: Any) -> str:
    """Текст ожидаемого расчета с живыми значениями для описания теста в отчете."""
    if isinstance(case, HeadDeltaScheduleCase):
        formula = f"HeadDelta = (PressDelta / Ro) * {head_calc_const.HEAD_COEFF}"
        return _format_expected_calc_text(formula, delta_recalc_steps(case, case_context))
    if isinstance(case, HeadCalcCase):
        formula = f"Head = (Press / Ro) * {head_calc_const.HEAD_COEFF} + Height"
        return _format_expected_calc_text(formula, head_recalc_steps(case, case_context))
    raise TypeError(f"Тип конфига {type(case).__name__} не поддерживается для ожидаемого расчета")


def _format_expected_calc_text(formula: str, recalc_steps: Tuple[RecalcStep, ...]) -> str:
    """Текст ожидаемого расчета: формула и ожидания пересчетов после каждой записи теста."""
    lines = [f"Формула: {formula}"]
    for step in recalc_steps:
        for check in step.checks:
            lines.append(f"После записи {step.action.tag}: {check.calc_text}")
    return "\n".join(lines)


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
    """Снимает слепок текущих известных значений тегов; подписка на теги выполняется отдельно."""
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
    """Плотность для расчета: отсутствующая, нечисловая или слишком низкая заменяется минимальной."""
    density = as_float(ro)
    if density is None or density < head_calc_const.MIN_DENSITY:
        return head_calc_const.MIN_DENSITY
    return density


def schedule_density(ro_schedule: Optional[float], ro: Optional[float]) -> float:
    """Плотность для расчета плановых отклонений: плановая, иначе фактическая, иначе минимальная."""
    scheduled_density = as_float(ro_schedule)
    if scheduled_density is not None:
        return calc_density(scheduled_density)
    return calc_density(ro)


def stabilized_dens_time(dens_time_s: float) -> int:
    """Время жизни плотности на сессию тестов: не меньше порога и больше исходного с запасом."""
    grown_s = int(dens_time_s * head_calc_const.DENS_TIME_GROW_FACTOR + head_calc_const.DENS_TIME_GROW_RESERVE_S)
    return max(head_calc_const.DENS_TIME_STABILIZE_MIN_S, grown_s)


def head_recalc_steps(case: Any, case_context: Any) -> Tuple[RecalcStep, ...]:
    """Ожидания пересчетов напора: промежуточный расчет после каждой записи и итоговый.

    После записи каждого входа алгоритм пересчитывает напор от новых входных
    значений. Входы, которые тест еще не записал, берутся из значений стенда до
    теста. Ожидание итогового пересчета строится от записанных тестом значений.
    """
    inputs = HeadInputs(
        press=case_context.press_before,
        ro=case_context.ro_before,
        height_correction=case_context.height_correction_before,
        manual=case.manual,
    )

    intermediate_expected_steps: List[RecalcStep] = []
    total = len(case.actions)
    last_action: Optional[WriteTag] = None
    for position, action in enumerate(case.actions, start=1):
        last_action = action
        inputs = _head_inputs_after(case, action, inputs)
        if position == total:
            continue
        intermediate_expected_steps.append(_head_intermediate_step(case, case_context, action, inputs))

    if last_action is None:
        raise ValueError(f"Конфиг {case.config_name} не задает действий - ожидания пересчетов не построены")
    return tuple(intermediate_expected_steps) + (_head_final_step(case, case_context, last_action),)


def _head_inputs_after(case: Any, action: WriteTag, inputs: HeadInputs) -> HeadInputs:
    """Входы формулы напора после записи теста."""
    action_attr = _attr_path(action, case.object_tag)
    value = None if action.invalid else as_float(action.value)
    if action_attr == head_calc_const.ATTR_PRESS:
        return replace(inputs, press=value)
    if action_attr == head_calc_const.ATTR_RO:
        return replace(inputs, ro=value)
    if action_attr == head_calc_const.ATTR_MANUAL:
        return replace(inputs, manual=False if action.invalid else bool(action.value))
    if action_attr == head_calc_const.ATTR_HEIGHT_CORRECTION:
        return replace(inputs, height_correction=value)
    return inputs


def _head_height(inputs: HeadInputs, case_context: Any) -> Optional[float]:
    """Высотная отметка для расчета: ручная в ручном режиме, иначе отметка стенда."""
    return inputs.height_correction if inputs.manual else case_context.height_before


def _head_intermediate_step(case: Any, case_context: Any, action: WriteTag, inputs: HeadInputs) -> RecalcStep:
    """Ожидание промежуточного пересчета напора после одной записи теста."""
    height = _head_height(inputs, case_context)
    expected_value = None if inputs.press is None or height is None else expected_head(inputs.press, inputs.ro, height)
    check = _head_check(
        object_tag=case.object_tag,
        action=action,
        press=inputs.press,
        density=calc_density(inputs.ro),
        height=height,
        expected_value=expected_value,
        final=False,
    )
    return RecalcStep(action=action, checks=(check,))


def _head_final_step(case: Any, case_context: Any, action: WriteTag) -> RecalcStep:
    """Ожидание итогового пересчета напора от значений, записанных действием теста."""
    ro_for_calc = case.ro if case.ro is not None else case_context.ro_before
    height_for_calc = case_context.height_before
    if case.manual and case.height_correction is not None:
        height_for_calc = case.height_correction
    expected_value = expected_head(case.press, ro_for_calc, height_for_calc)
    if not case.expected_head_invalid and expected_value is None:
        raise ValueError(f"Конфиг {case.config_name} не задает записываемое давление - ожидаемый расчет не выполнен")
    check = _head_check(
        object_tag=case.object_tag,
        action=action,
        press=case.press,
        density=calc_density(ro_for_calc),
        height=height_for_calc,
        expected_value=expected_value,
        final=True,
        expected_invalid=case.expected_head_invalid,
    )
    return RecalcStep(action=action, checks=(check,))


def _delta_schedule_checks(case: HeadDeltaScheduleCase) -> Tuple[DeltaScheduleCheck, ...]:
    """Проверки планового отклонения напора, задаваемые конфигом."""
    return (
        DeltaScheduleCheck(
            check_step=case.check_step,
            head_attr=case.head_attr,
            press_attr=case.press_attr,
            press_delta=case.press_delta,
        ),
    )


def delta_recalc_steps(case: HeadDeltaScheduleCase, case_context: Any) -> Tuple[RecalcStep, ...]:
    """Ожидания пересчетов плановых отклонений напора: промежуточные и итоговые.

    Запись каждого входа пересчитывает все плановые отклонения напора. Входы,
    которые тест еще не записал, берутся из значений стенда до теста.
    """
    checks = _delta_schedule_checks(case)
    inputs = _delta_inputs_before(case, case_context, checks)

    intermediate_expected_steps: List[RecalcStep] = []
    total = len(case.actions)
    last_action: Optional[WriteTag] = None
    for position, action in enumerate(case.actions, start=1):
        last_action = action
        inputs = _delta_inputs_after(case, action, inputs)
        if position == total:
            continue
        intermediate_expected_steps.append(_delta_intermediate_step(case, action, checks, inputs))

    if last_action is None:
        raise ValueError(f"Конфиг {case.config_name} не задает действий - ожидания пересчетов не построены")
    return tuple(intermediate_expected_steps) + (_delta_final_step(case, last_action, checks, inputs),)


def _delta_inputs_before(case: Any, case_context: Any, checks: Tuple[DeltaScheduleCheck, ...]) -> DeltaInputs:
    """Входы расчета плановых отклонений до действий теста."""
    return DeltaInputs(
        press_deltas={
            item.press_attr: snapshot_value(case_context.snapshot_before, tag(case.object_tag, item.press_attr))
            for item in checks
        },
        ro_schedule=snapshot_value(
            case_context.snapshot_before, tag(case.object_tag, head_calc_const.ATTR_RO_SCHEDULE)
        ),
        ro=case_context.ro_before,
    )


def _delta_inputs_after(case: Any, action: WriteTag, inputs: DeltaInputs) -> DeltaInputs:
    """Входы расчета плановых отклонений после записи теста."""
    action_attr = _attr_path(action, case.object_tag)
    value = None if action.invalid else as_float(action.value)
    if action_attr in head_calc_const.DELTA_SCHEDULE_PRESS_ATTRS:
        press_deltas = dict(inputs.press_deltas)
        press_deltas[action_attr] = value
        return replace(inputs, press_deltas=press_deltas)
    if action_attr == head_calc_const.ATTR_RO_SCHEDULE:
        return replace(inputs, ro_schedule=value)
    return inputs


def _delta_intermediate_step(
    case: Any,
    action: WriteTag,
    checks: Tuple[DeltaScheduleCheck, ...],
    inputs: DeltaInputs,
) -> RecalcStep:
    """Ожидания промежуточных пересчетов плановых отклонений после одной записи теста."""
    density = schedule_density(inputs.ro_schedule, inputs.ro)
    step_checks: List[RecalcCheck] = []
    for item in checks:
        press_delta = inputs.press_deltas[item.press_attr]
        expected_value = None if press_delta is None else expected_delta_head(press_delta, density)
        step_checks.append(
            _delta_check(
                item=item,
                object_tag=case.object_tag,
                action=action,
                press_delta=press_delta,
                density=density,
                expected_value=expected_value,
                final=False,
            )
        )
    return RecalcStep(action=action, checks=tuple(step_checks))


def _delta_final_step(
    case: Any,
    action: WriteTag,
    checks: Tuple[DeltaScheduleCheck, ...],
    inputs: DeltaInputs,
) -> RecalcStep:
    """Ожидания итоговых пересчетов плановых отклонений от записанных действием теста значений.

    Плотность берется по цепочке KipHeadAlg.getKipScheduleDensityWithFallback:
    записанная плановая, иначе плановая до действия, иначе фактическая.
    """
    density_source = case.ro_schedule if case.ro_schedule is not None else inputs.ro_schedule
    density_for_calc = schedule_density(density_source, inputs.ro)
    final_checks: List[RecalcCheck] = []
    for item in checks:
        expected_value = expected_delta_head(item.press_delta, density_for_calc)
        if expected_value is None:
            raise ValueError(
                f"Конфиг {case.config_name} не задает отклонение давления {item.press_attr} - "
                f"ожидаемое отклонение {item.head_attr} не рассчитано"
            )
        final_checks.append(
            _delta_check(
                item=item,
                object_tag=case.object_tag,
                action=action,
                press_delta=item.press_delta,
                density=density_for_calc,
                expected_value=expected_value,
                final=True,
            )
        )
    return RecalcStep(action=action, checks=tuple(final_checks))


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
    # Ожидаемая невалидность: явное ожидание конфига либо недоступный вход расчета
    expected_invalid = expected_invalid or expected_value is None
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
        check_step=target_check_step(check_step),
        state_check_step=target_check_step(state_check_step),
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
    # Ожидаемая невалидность: недоступный вход расчета (отклонение давления не записано и нет до теста)
    expected_invalid = expected_invalid or expected_value is None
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
        check_step=target_check_step(check_step),
        state_check_step=target_check_step(state_check_step),
        field_name=item.head_attr,
        tag=tag(object_tag, item.head_attr),
        expected_value=None if expected_invalid else expected_value,
        expected_invalid=expected_invalid,
        calc_text=calc_text,
    )


def _attr_path(action: Action, object_tag: str) -> str:
    """Путь атрибута записи относительно тега объекта."""
    return _action_tag(action).removeprefix(object_tag)
