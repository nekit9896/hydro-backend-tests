"""Тесты расчета напора (алгоритм KipHeadAlg).

Запуск (в CI): pytest integr_hydro_calc_tests/test_hydro_calc_head.py -m integration -q
"""

from __future__ import annotations

import allure
from sdku_test_tools.clients.hmi_client import HmiClient
from sdku_test_tools.clients.ws_client import HotlinkClient

from models.head_calc import HeadCalcCase, HeadDeltaScheduleCase
from scenarios.hydro_calc.head_calc import run_head_calc_check, run_head_delta_schedule_check


def test_head_calc(config: HeadCalcCase, hmi: HmiClient, hotlink: HotlinkClient, case_context) -> None:
    """Расчет напора: запись давления и сверка с формулой."""
    _apply_allure(config)
    run_head_calc_check(config, hmi=hmi, hotlink=hotlink, case_context=case_context)


def test_head_delta_schedule(
    config: HeadDeltaScheduleCase, hmi: HmiClient, hotlink: HotlinkClient, case_context
) -> None:
    """Плановые отклонения напора: запись отклонений давления и сверка с формулой."""
    _apply_allure(config)
    run_head_delta_schedule_check(config, hmi=hmi, hotlink=hotlink, case_context=case_context)


def _apply_allure(config) -> None:
    """Оформляет тест в отчете: тег алгоритма, название и описание из конфига."""
    allure.dynamic.tag(config.algorithm)
    allure.dynamic.title(f"[{config.algorithm}] {config.title}")
    allure.dynamic.description(config.description)
