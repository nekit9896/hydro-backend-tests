"""Сценарии проверки расчета напора сервиса hydro-calculation.

Сценарии выполняют действия теста из конфига по одной записи и ждут пересчет
после каждой записи. Слепок тегов и чтение входов выполняет фикстура
case_context, восстановление значений после теста - тоже она.
"""

from __future__ import annotations

from typing import Dict, List, Optional

import allure
from sdku_test_tools.clients.hmi_client import HmiClient
from sdku_test_tools.clients.ws_client import HotlinkClient
from sdku_test_tools.utils.records import TagValue

from constants import head_calc as head_calc_const
from models.head_calc import DeltaScheduleCheck, HeadCalcCase, HeadDeltaScheduleCase
from utils.helpers import head_calc_helpers as helpers
from utils.helpers.asserts import SoftAssertions, StepCheck


def run_head_calc_check(case: HeadCalcCase, *, hmi: HmiClient, hotlink: HotlinkClient, case_context) -> None:
    """Проверяет расчет напора: запись входов по одной и сверка каждого пересчета с формулой.

    После каждой записи ждем ее пересчет - промежуточный или итоговый.
    Все проверки выполняются в конце одним блоком: отчет показывает
    расхождения по порядку шагов расчета.
    """
    with allure.step("Ожидаемый расчет пересчетов напора по формуле"):
        recalc_steps = helpers.head_recalc_steps(case, case_context)
        lines = [f"Формула: Head = (Press / Ro) * {head_calc_const.HEAD_COEFF} + Height"]
        for step in recalc_steps:
            for check in step.checks:
                lines.append(f"После записи {step.action.tag}: {check.calc_text}")
        allure.attach("\n".join(lines), name="Ожидаемый расчет", attachment_type=allure.attachment_type.TEXT)

    press_tag = helpers.tag(case.object_tag, head_calc_const.ATTR_PRESS)
    with allure.step("Выполнение действий теста из конфига и ожидание пересчетов напора"):
        recalc_records: List[Dict[str, Optional[TagValue]]] = []
        for step in recalc_steps:
            with allure.step(f"Действие: записать {step.action.tag} = {step.action.value} - ожидается пересчет напора"):
                # Граница ожидания - перед записью: слепок до действия пересчетом не считается
                hotlink.mark_wait_start()
                helpers.execute_action(hotlink, step.action)
                step_records: Dict[str, Optional[TagValue]] = {}
                if step.action.tag == press_tag:
                    # Ответ на записанное давление - подтверждение записи
                    step_records[press_tag] = helpers.wait_recalc_value(
                        hotlink, press_tag, timeout_s=case.wait_timeout_s
                    )
                for check in step.checks:
                    step_records[check.tag] = helpers.wait_recalc_value(
                        hotlink, check.tag, timeout_s=case.wait_timeout_s
                    )
                recalc_records.append(step_records)

    with SoftAssertions() as soft:
        for step, step_records in zip(recalc_steps, recalc_records, strict=True):
            if step.action.tag == press_tag:
                press_record = step_records.get(press_tag)
                press_after = helpers.as_float(press_record.value if press_record is not None else None)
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

            for check in step.checks:
                head_record = step_records.get(check.tag)
                head_after = helpers.as_float(head_record.value if head_record is not None else None)
                head_invalid_after = bool(head_record.invalid) if head_record is not None else None
                recalc_arrived = head_record is not None
                if not recalc_arrived:
                    StepCheck(check.check_step, check.field_name, failures=soft).actual(
                        recalc_arrived
                    ).is_true_with_details(
                        f"Пересчет напора получен за {case.wait_timeout_s} с",
                        f"Расчет не произошел за {case.wait_timeout_s} с",
                    )
                elif check.expected_invalid:
                    StepCheck(check.state_check_step, check.field_name, failures=soft).actual(
                        head_invalid_after
                    ).is_not_none()
                    StepCheck(check.check_step, check.field_name, failures=soft).actual(head_invalid_after).equal_to(
                        True
                    )
                elif head_after is None:
                    StepCheck(check.state_check_step, check.field_name, failures=soft).actual(head_after).is_not_none()
                else:
                    StepCheck(check.check_step, check.field_name, failures=soft).actual(head_after).is_close_to(
                        check.expected_value,
                        head_calc_const.ABS_TOLERANCE_M,
                        extra_info=check.calc_text,
                    )


def run_head_delta_schedule_check(
    case: HeadDeltaScheduleCase, *, hmi: HmiClient, hotlink: HotlinkClient, case_context
) -> None:
    """Проверяет расчет плановых отклонений напора: запись входов по одной и сверка каждого пересчета.

    Запись каждого входа пересчитывает все плановые отклонения напора - после
    каждой записи ждем их пересчеты. Все проверки выполняются в конце одним
    блоком: отчет показывает расхождения по порядку шагов расчета.
    """
    checks = (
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

    with allure.step("Ожидаемый расчет пересчетов плановых отклонений напора по формуле"):
        recalc_steps = helpers.delta_recalc_steps(case, case_context, checks)
        lines = [f"Формула: HeadDelta = (PressDelta / Ro) * {head_calc_const.HEAD_COEFF}"]
        for step in recalc_steps:
            for check in step.checks:
                lines.append(f"После записи {step.action.tag}: {check.calc_text}")
        allure.attach("\n".join(lines), name="Ожидаемый расчет", attachment_type=allure.attachment_type.TEXT)

    with allure.step("Выполнение действий теста из конфига и ожидание пересчетов плановых отклонений"):
        recalc_records: List[Dict[str, Optional[TagValue]]] = []
        for step in recalc_steps:
            with allure.step(
                f"Действие: записать {step.action.tag} = {step.action.value} - ожидается пересчет плановых отклонений"
            ):
                # Граница ожидания - перед записью: слепок до действия пересчетом не считается
                hotlink.mark_wait_start()
                helpers.execute_action(hotlink, step.action)
                step_records: Dict[str, Optional[TagValue]] = {}
                for check in step.checks:
                    step_records[check.tag] = helpers.wait_recalc_value(
                        hotlink, check.tag, timeout_s=case.wait_timeout_s
                    )
                recalc_records.append(step_records)

    with SoftAssertions() as soft:
        for step, step_records in zip(recalc_steps, recalc_records, strict=True):
            for check in step.checks:
                head_record = step_records.get(check.tag)
                head_after = helpers.as_float(head_record.value if head_record is not None else None)
                head_invalid_after = bool(head_record.invalid) if head_record is not None else None
                recalc_arrived = head_record is not None
                if not recalc_arrived:
                    StepCheck(check.check_step, check.field_name, failures=soft).actual(
                        recalc_arrived
                    ).is_true_with_details(
                        f"Пересчет отклонения напора получен за {case.wait_timeout_s} с",
                        f"Расчет не произошел за {case.wait_timeout_s} с",
                    )
                elif check.expected_invalid:
                    StepCheck(check.state_check_step, check.field_name, failures=soft).actual(
                        head_invalid_after
                    ).is_not_none()
                    StepCheck(check.check_step, check.field_name, failures=soft).actual(head_invalid_after).equal_to(
                        True
                    )
                elif head_after is None:
                    StepCheck(check.state_check_step, check.field_name, failures=soft).actual(head_after).is_not_none()
                else:
                    StepCheck(check.check_step, check.field_name, failures=soft).actual(head_after).is_close_to(
                        check.expected_value,
                        head_calc_const.ABS_TOLERANCE_M,
                        extra_info=check.calc_text,
                    )
