"""Тесты расчета напора (алгоритм KipHeadAlg).

Запуск (в CI): pytest integr_hydro_calc_tests/test_hydro_calc_head.py -m integration -q
"""

from __future__ import annotations

from typing import Any

import allure
from sdku_test_tools.clients.ws_client import HotlinkClient

from models.head_calc import HeadCalcCase, HeadDeltaScheduleCase
from scenarios.hydro_calc.head_calc import run_head_calc_check, run_head_delta_schedule_check
from utils.helpers import head_calc_helpers as helpers


def test_head_calc(config: HeadCalcCase, hotlink: HotlinkClient, case_context) -> None:
    """Расчет напора: запись давления и сверка с формулой."""
    _apply_allure(config, case_context)
    run_head_calc_check(config, hotlink=hotlink, case_context=case_context)


def test_head_delta_schedule(config: HeadDeltaScheduleCase, hotlink: HotlinkClient, case_context) -> None:
    """Плановые отклонения напора: запись отклонений давления и сверка с формулой."""
    _apply_allure(config, case_context)
    run_head_delta_schedule_check(config, hotlink=hotlink, case_context=case_context)


def _apply_allure(config: HeadCalcCase | HeadDeltaScheduleCase, case_context: Any) -> None:
    """Оформляет тест в отчете: тег алгоритма, название и описание с ожидаемым расчетом."""
    allure.dynamic.tag(config.algorithm)
    allure.dynamic.title(f"[{config.algorithm}] {config.title} для тега {config.object_tag}")
    expected_calc_block = f"Ожидаемый расчет:\n{helpers.expected_calc_text(config, case_context)}"
    description = f"{config.description}\n\n{expected_calc_block}" if config.description else expected_calc_block
    if config.additional_info:
        description = f"{description}\n\n{config.additional_info}"
    allure.dynamic.description(description)
