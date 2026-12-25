"""Сценарии проверки расчета напора сервиса hydro-calculation.

Сценарии выполняют действия теста из конфига по одной записи и ждут пересчет
после каждой записи. Слепок тегов и чтение входов выполняет фикстура
case_context, восстановление значений после теста - тоже она.
"""

from __future__ import annotations

from typing import Dict, List, Optional

import allure
from sdku_test_tools.clients.ws_client import HotlinkClient
from sdku_test_tools.utils.records import TagValue

from constants import head_calc as head_calc_const
from constants import timeouts as timeouts_const
from models.head_calc import HeadCalcCase, HeadDeltaScheduleCase, WriteConfirmation
from utils.helpers import head_calc_helpers as helpers
from utils.helpers.asserts import SoftAssertions, StepCheck


def run_head_calc_check(case: HeadCalcCase, *, hotlink: HotlinkClient, case_context) -> None:
    """Проверяет расчет напора: запись входов по одной и сверка каждого пересчета с формулой.

    После каждой записи ждем ее пересчет - промежуточный или итоговый.
    Все проверки выполняются в конце одним блоком: отчет показывает
    расхождения по порядку шагов расчета.
    """
    timeout_s = case.wait_timeout_s if case.wait_timeout_s is not None else timeouts_const.DEFAULT_WAIT_TIMEOUT_S
    recalc_steps = helpers.head_recalc_steps(case, case_context)

    with allure.step("Выполнение действий теста из конфига и ожидание пересчетов напора"):
        recalc_records: List[Dict[str, Optional[TagValue]]] = []
        write_confirmations: List[WriteConfirmation] = []
        for step in recalc_steps:
            with allure.step(
                f"Действие: hmi-backend → запись в топик: {step.action.tag} = {step.action.value}; "
                "ожидается пересчет напора hydro-calculation"
            ):
                # Граница ожидания - перед записью: слепок до действия пересчетом не считается
                hotlink.mark_wait_start()
                write_confirmations.append(helpers.write_action(hotlink, step.action, timeout_s=timeout_s))
                step_records: Dict[str, Optional[TagValue]] = {}
                for check in step.checks:
                    step_records[check.tag] = helpers.wait_recalc_value(hotlink, check.tag, timeout_s=timeout_s)
                recalc_records.append(step_records)

    with allure.step("Проверки результатов теста"):
        with SoftAssertions() as soft:
            for step, confirmation, step_records in zip(recalc_steps, write_confirmations, recalc_records, strict=True):
                helpers.check_write_confirmation(
                    soft,
                    action=step.action,
                    object_tag=case.object_tag,
                    confirmation=confirmation,
                    timeout_s=timeout_s,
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
                            f"Пересчет напора получен за {timeout_s} с",
                            f"Расчет не произошел за {timeout_s} с",
                        )
                    elif check.expected_invalid:
                        StepCheck(check.state_check_step, check.field_name, failures=soft).actual(
                            head_invalid_after
                        ).is_not_none()
                        StepCheck(check.check_step, check.field_name, failures=soft).actual(
                            head_invalid_after
                        ).equal_to(True)
                    elif head_after is None:
                        StepCheck(check.state_check_step, check.field_name, failures=soft).actual(
                            head_after
                        ).is_not_none()
                    else:
                        StepCheck(check.check_step, check.field_name, failures=soft).actual(head_after).is_close_to(
                            check.expected_value,
                            head_calc_const.ABS_TOLERANCE_M,
                            extra_info=check.calc_text,
                        )


def run_head_delta_schedule_check(case: HeadDeltaScheduleCase, *, hotlink: HotlinkClient, case_context) -> None:
    """Проверяет расчет планового отклонения напора: запись входов по одной и сверка каждого пересчета.

    Конфиг задает пару "отклонение давления -> отклонение напора". После каждой
    записи ждем ее пересчет - промежуточный или итоговый. Все проверки
    выполняются в конце одним блоком: отчет показывает расхождения по порядку
    шагов расчета.
    """
    timeout_s = case.wait_timeout_s if case.wait_timeout_s is not None else timeouts_const.DEFAULT_WAIT_TIMEOUT_S
    recalc_steps = helpers.delta_recalc_steps(case, case_context)

    with allure.step("Выполнение действий теста из конфига и ожидание пересчетов плановых отклонений"):
        recalc_records: List[Dict[str, Optional[TagValue]]] = []
        write_confirmations: List[WriteConfirmation] = []
        for step in recalc_steps:
            with allure.step(
                f"Действие: hmi-backend → запись в топик: {step.action.tag} = {step.action.value}; "
                "ожидается пересчет плановых отклонений напора hydro-calculation"
            ):
                # Граница ожидания - перед записью: слепок до действия пересчетом не считается
                hotlink.mark_wait_start()
                write_confirmations.append(helpers.write_action(hotlink, step.action, timeout_s=timeout_s))
                step_records: Dict[str, Optional[TagValue]] = {}
                for check in step.checks:
                    step_records[check.tag] = helpers.wait_recalc_value(hotlink, check.tag, timeout_s=timeout_s)
                recalc_records.append(step_records)

    with allure.step("Проверки результатов теста"):
        with SoftAssertions() as soft:
            for step, confirmation, step_records in zip(recalc_steps, write_confirmations, recalc_records, strict=True):
                helpers.check_write_confirmation(
                    soft,
                    action=step.action,
                    object_tag=case.object_tag,
                    confirmation=confirmation,
                    timeout_s=timeout_s,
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
                            f"Пересчет отклонения напора получен за {timeout_s} с",
                            f"Расчет не произошел за {timeout_s} с",
                        )
                    elif check.expected_invalid:
                        StepCheck(check.state_check_step, check.field_name, failures=soft).actual(
                            head_invalid_after
                        ).is_not_none()
                        StepCheck(check.check_step, check.field_name, failures=soft).actual(
                            head_invalid_after
                        ).equal_to(True)
                    elif head_after is None:
                        StepCheck(check.state_check_step, check.field_name, failures=soft).actual(
                            head_after
                        ).is_not_none()
                    else:
                        StepCheck(check.check_step, check.field_name, failures=soft).actual(head_after).is_close_to(
                            check.expected_value,
                            head_calc_const.ABS_TOLERANCE_M,
                            extra_info=check.calc_text,
                        )
