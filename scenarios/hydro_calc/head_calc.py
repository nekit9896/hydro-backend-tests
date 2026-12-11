"""Сценарии проверки расчета напора сервиса hydro-calculation.

Сценарий выполняет действия теста из конфига (запись тегов) и проверяет
результат по формуле. Слепок тегов и чтение входов выполняет фикстура
case_context, восстановление значений после теста - тоже она.
"""

from __future__ import annotations

from typing import Tuple

import allure
from sdku_test_tools.clients.hmi_client import HmiClient
from sdku_test_tools.clients.ws_client import HotlinkClient

from constants import head_calc as head_calc_const
from models.head_calc import DeltaScheduleCheck, HeadCalcCase, HeadDeltaScheduleCase
from utils.helpers import head_calc_helpers as helpers
from utils.helpers.asserts import SoftAssertions, StepCheck


def run_head_calc_check(case: HeadCalcCase, *, hmi: HmiClient, hotlink: HotlinkClient, case_context) -> None:
    """Проверяет расчет напора: действия теста из конфига, сверка результата с формулой."""
    with allure.step("Выполнение действий теста из конфига"):
        helpers.execute_actions(hotlink, case.actions)

        # Плотность и высотная отметка берутся из конфига, если тест их записывает,
        # иначе - живые значения стенда до действия.
        ro_for_calc = case.ro if case.ro is not None else case_context.ro_before
        height_for_calc = case_context.height_before
        if case.manual and case.height_correction is not None:
            height_for_calc = case.height_correction
        expected = helpers.expected_head(case.press, ro_for_calc, height_for_calc)
        density_for_calc = helpers.calc_density(ro_for_calc)

    with allure.step("Расчет ожидаемого напора по формуле"):
        allure.attach(
            (
                f"Формула: Head = (Press / Ro) * {head_calc_const.HEAD_COEFF} + Height\n"
                f"Press (записывается действием теста) = {case.press}\n"
                f"Ro = {ro_for_calc} -> плотность для расчета = {density_for_calc} (с учетом минимальной)\n"
                f"Height (отметка для расчета) = {height_for_calc}\n"
                f"Ожидаемый напор = {expected}"
            ),
            name="Ожидаемый расчет",
            attachment_type=allure.attachment_type.TEXT,
        )

    with allure.step("Ожидание результата расчета напора"):
        head_tag = helpers.tag(case.object_tag, head_calc_const.ATTR_HEAD)
        if case.expected_head_invalid:
            head_record = helpers.wait_invalid_value(hotlink, head_tag, timeout_s=case.wait_timeout_s)
        else:
            head_record = helpers.wait_close_value(hotlink, head_tag, expected=expected, timeout_s=case.wait_timeout_s)
        head_after = helpers.as_float(head_record.value if head_record is not None else None)
        head_invalid_after = bool(head_record.invalid) if head_record is not None else None

        press_record = helpers.wait_close_value(
            hotlink,
            helpers.tag(case.object_tag, head_calc_const.ATTR_PRESS),
            expected=case.press,
            timeout_s=case.wait_timeout_s,
        )
        press_after = helpers.as_float(press_record.value if press_record is not None else None)

    with SoftAssertions() as soft:
        if press_after is None:
            StepCheck("Записанное давление должно быть доступно", "Press", failures=soft).actual(
                press_after
            ).is_not_none()
        elif case.press is None:
            raise ValueError(f"Конфиг {case.config_name} не задает записываемое давление")
        else:
            StepCheck("Записанное давление должно быть подтверждено", "Press", failures=soft).actual(
                press_after
            ).is_close_to(
                case.press,
                head_calc_const.PRESS_CONFIRM_TOLERANCE_MPA,
                extra_info=f"Давление, записанное действием теста: Press = {case.press}",
            )

        if case.expected_head_invalid:
            if head_invalid_after is None:
                StepCheck("Состояние расчетного напора должно быть получено", "Head.invalid", failures=soft).actual(
                    head_invalid_after
                ).is_not_none()
            else:
                StepCheck("Расчетный напор должен стать невалидным", "Head.invalid", failures=soft).actual(
                    head_invalid_after
                ).equal_to(True)
        else:
            if head_after is None:
                StepCheck("Расчетный напор должен быть рассчитан", "Head", failures=soft).actual(
                    head_after
                ).is_not_none()
            elif expected is None:
                raise ValueError(f"Конфиг {case.config_name} не задает давление - ожидаемый напор не рассчитан")
            else:
                StepCheck(
                    "Расчетный напор должен совпадать с формулой от значений стенда", "Head", failures=soft
                ).actual(head_after).is_close_to(
                    expected,
                    head_calc_const.ABS_TOLERANCE_M,
                    extra_info=(
                        f"Head = ({case.press} / {density_for_calc}) * {head_calc_const.HEAD_COEFF}"
                        f" + {height_for_calc} = {expected}"
                    ),
                )


def run_head_delta_schedule_check(
    case: HeadDeltaScheduleCase, *, hmi: HmiClient, hotlink: HotlinkClient, case_context
) -> None:
    """Проверяет расчет плановых отклонений напора: действия из конфига, сверка с формулой."""
    with allure.step("Выполнение действий теста из конфига"):
        helpers.execute_actions(hotlink, case.actions)

        # Плановая плотность записывается действием теста; без нее расчет идет от фактической плотности стенда.
        density_for_calc = case.ro_schedule if case.ro_schedule is not None else case_context.ro_before
        checks = _delta_schedule_checks(case)

    with allure.step("Расчет ожидаемых плановых отклонений напора по формуле"):
        expected_by_head_attr = {
            item.head_attr: helpers.expected_delta_head(item.press_delta, density_for_calc) for item in checks
        }
        allure.attach(
            _delta_expected_text(checks, density_for_calc, expected_by_head_attr),
            name="Ожидаемый расчет",
            attachment_type=allure.attachment_type.TEXT,
        )

    with allure.step("Ожидание пересчета плановых отклонений напора"):
        head_after_by_attr = {}
        for item in checks:
            record = helpers.wait_close_value(
                hotlink,
                helpers.tag(case.object_tag, item.head_attr),
                expected=expected_by_head_attr[item.head_attr],
                timeout_s=case.wait_timeout_s,
            )
            head_after_by_attr[item.head_attr] = helpers.as_float(record.value if record is not None else None)

    with SoftAssertions() as soft:
        for item in checks:
            expected = expected_by_head_attr[item.head_attr]
            head_after = head_after_by_attr[item.head_attr]
            if head_after is None:
                StepCheck("Расчетное отклонение напора должно быть рассчитано", item.head_attr, failures=soft).actual(
                    head_after
                ).is_not_none()
            elif expected is None:
                raise ValueError(
                    f"Конфиг {case.config_name} не задает отклонение давления {item.press_attr} - "
                    f"ожидаемое отклонение {item.head_attr} не рассчитано"
                )
            else:
                StepCheck(item.check_step, item.head_attr, failures=soft).actual(head_after).is_close_to(
                    expected,
                    head_calc_const.ABS_TOLERANCE_M,
                    extra_info=(
                        f"{item.head_attr} = ({item.press_delta} / {density_for_calc}) * "
                        f"{head_calc_const.HEAD_COEFF} = {expected}"
                    ),
                )


def _delta_schedule_checks(case: HeadDeltaScheduleCase) -> Tuple[DeltaScheduleCheck, ...]:
    """Состав проверок плановых отклонений: какие отклонения напора пересчитываются из каких отклонений давления."""
    return (
        DeltaScheduleCheck(
            check_step="Верхнее плановое отклонение напора пересчитывается из отклонения давления",
            head_attr=head_calc_const.ATTR_HEAD_DELTA_SCHEDULE_MAX,
            press_attr=head_calc_const.ATTR_PRESS_DELTA_SCHEDULE_MAX,
            press_delta=case.press_delta_schedule_max,
        ),
        DeltaScheduleCheck(
            check_step="Нижнее плановое отклонение напора пересчитывается из отклонения давления",
            head_attr=head_calc_const.ATTR_HEAD_DELTA_SCHEDULE_MIN,
            press_attr=head_calc_const.ATTR_PRESS_DELTA_SCHEDULE_MIN,
            press_delta=case.press_delta_schedule_min,
        ),
        DeltaScheduleCheck(
            check_step="Максимальное плановое отклонение напора пересчитывается из отклонения давления",
            head_attr=head_calc_const.ATTR_HEAD_DELTA_SCHEDULE_RANGE_MAX,
            press_attr=head_calc_const.ATTR_PRESS_DELTA_SCHEDULE_RANGE_MAX,
            press_delta=case.press_delta_schedule_range_max,
        ),
        DeltaScheduleCheck(
            check_step="Минимальное плановое отклонение напора пересчитывается из отклонения давления",
            head_attr=head_calc_const.ATTR_HEAD_DELTA_SCHEDULE_RANGE_MIN,
            press_attr=head_calc_const.ATTR_PRESS_DELTA_SCHEDULE_RANGE_MIN,
            press_delta=case.press_delta_schedule_range_min,
        ),
    )


def _delta_expected_text(checks: Tuple[DeltaScheduleCheck, ...], density_for_calc, expected_by_head_attr) -> str:
    """Текст ожидаемого расчета плановых отклонений для вложения в отчет."""
    lines = [
        f"Формула: HeadDelta = (PressDelta / Ro) * {head_calc_const.HEAD_COEFF}",
        f"Ro (плотность для расчета) = {density_for_calc}",
    ]
    for item in checks:
        lines.append(
            f"{item.head_attr} = ({item.press_delta} / {density_for_calc}) * {head_calc_const.HEAD_COEFF}"
            f" = {expected_by_head_attr[item.head_attr]}"
        )
    return "\n".join(lines)
