"""Сценарии проверки расчета напора сервиса hydro-calculation.

Сценарий выполняет действия теста из конфига (запись тегов) и проверяет
результат по формуле. Слепок тегов и чтение входов выполняет фикстура
case_context, восстановление значений после теста - тоже она.
"""

from __future__ import annotations

import allure
from sdku_test_tools.clients.hmi_client import HmiClient
from sdku_test_tools.clients.ws_client import HotlinkClient
from sdku_test_tools.utils.logging import get_logger

from constants.head_calc import (
    ABS_TOLERANCE_M,
    ATTR_HEAD,
    ATTR_HEAD_DELTA_SCHEDULE_MAX,
    ATTR_HEAD_DELTA_SCHEDULE_MIN,
    ATTR_HEAD_DELTA_SCHEDULE_RANGE_MAX,
    ATTR_HEAD_DELTA_SCHEDULE_RANGE_MIN,
    ATTR_PRESS_DELTA_SCHEDULE_MAX,
    ATTR_PRESS_DELTA_SCHEDULE_MIN,
    ATTR_PRESS_DELTA_SCHEDULE_RANGE_MAX,
    ATTR_PRESS_DELTA_SCHEDULE_RANGE_MIN,
    ATTR_RO, ATTR_PRESS,
)
from models.head_calc import HeadCalcCase, HeadDeltaScheduleCase
from utils.helpers.asserts import SoftAssertions, StepCheck
from utils.helpers.head_calc_helpers import execute_actions, expected_delta_head, expected_head, is_head_close, tag

logger = get_logger(__name__)


def run_head_calc_check(case: HeadCalcCase, *, hmi: HmiClient, hotlink: HotlinkClient, case_context) -> None:
    """Проверяет расчет напора: действия теста из конфига, сверка с формулой."""
    ro_before = case_context.ro_before
    height_before = case_context.height_before

    with allure.step("Выполнение действий теста из конфига"):
        execute_actions(hotlink, case.actions)

    with allure.step("Ожидание пересчета напора"):
        head_tag = tag(case.object_tag, ATTR_HEAD)
        head_after = hotlink.wait_value(head_tag, timeout_s=case.wait_timeout_s)

    with allure.step("Расчет ожидаемого напора по формуле от значений до действия"):
        height_for_calc = height_before
        if case.manual and case.height_correction is not None:
            height_for_calc = case.height_correction
        expected = expected_head(case.press, ro_before, height_for_calc)
        logger.info(
            "Ожидаемый напор: давление=%s, плотность=%s, высота=%s -> напор=%s",
            case.press,
            ro_before,
            height_for_calc,
            expected,
        )

    with allure.step("Проверки результата расчета"):
        head_value = head_after.value if head_after else None
        press_after = hotlink.last_value(tag(case.object_tag, ATTR_PRESS))
        press_value_after = press_after.value if press_after else None
        with SoftAssertions() as soft:
            StepCheck("Расчетный напор должен совпадать с формулой от значений стенда", "Head", failures=soft).actual(
                head_value
            ).is_close_to(expected, ABS_TOLERANCE_M)
            StepCheck("Записанное давление должно быть подтверждено", "Press", failures=soft).actual(
                press_value_after
            ).is_close_to(case.press, 1e-6)


def run_head_delta_schedule_check(
    case: HeadDeltaScheduleCase, *, hmi: HmiClient, hotlink: HotlinkClient, case_context
) -> None:
    """Проверяет расчет плановых отклонений напора: действия из конфига, сверка с формулой."""
    ro_before = case_context.ro_before

    with allure.step("Выполнение действий теста из конфига"):
        execute_actions(hotlink, case.actions)

    with allure.step("Ожидание пересчета и проверки по формуле отклонений напора"):
        density_before = case.ro_schedule if case.ro_schedule is not None else ro_before
        checks = (
            (
                "Верхнее плановое отклонение напора пересчитывается из отклонения давления",
                ATTR_HEAD_DELTA_SCHEDULE_MAX,
                ATTR_PRESS_DELTA_SCHEDULE_MAX,
                case.press_delta_schedule_max,
            ),
            (
                "Нижнее плановое отклонение напора пересчитывается из отклонения давления",
                ATTR_HEAD_DELTA_SCHEDULE_MIN,
                ATTR_PRESS_DELTA_SCHEDULE_MIN,
                case.press_delta_schedule_min,
            ),
            (
                "Максимальное плановое отклонение напора пересчитывается из отклонения давления",
                ATTR_HEAD_DELTA_SCHEDULE_RANGE_MAX,
                ATTR_PRESS_DELTA_SCHEDULE_RANGE_MAX,
                case.press_delta_schedule_range_max,
            ),
            (
                "Минимальное плановое отклонение напора пересчитывается из отклонения давления",
                ATTR_HEAD_DELTA_SCHEDULE_RANGE_MIN,
                ATTR_PRESS_DELTA_SCHEDULE_RANGE_MIN,
                case.press_delta_schedule_range_min,
            ),
        )
        expected = expected_delta_head(checks[0][3], density_before)
        logger.info("Плотность для расчета: %s", density_before)
        with SoftAssertions() as soft:
            for check_step, head_attr, press_attr, delta_value in checks:
                head_after = hotlink.wait_value(tag(case.object_tag, head_attr), timeout_s=case.wait_timeout_s)
                head_value = head_after.value if head_after else None
                expected_delta = expected_delta_head(delta_value, density_before)
                StepCheck(check_step, head_attr, failures=soft).actual(head_value).is_close_to(
                    expected_delta, ABS_TOLERANCE_M
                )
