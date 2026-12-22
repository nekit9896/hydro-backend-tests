"""Conftest интеграционных тестов hydro-calculation.

Создает клиенты стенда и фикстуру тестового контекста: слепок тегов до
теста, чтение входных значений, финальный слепок и восстановление значений после теста.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, Iterator, Optional

import allure
import pytest
from sdku_test_tools.clients.hmi_client import HmiClient, HmiClientConfig
from sdku_test_tools.clients.ws_client import HotlinkClient
from sdku_test_tools.utils.records import TagValue

from constants import head_calc as head_calc_const
from utils.helpers import head_calc_helpers as helpers
from utils.helpers.asserts import StepCheck


@dataclass
class CaseContext:
    """Данные теста, подготовленные до его действий."""

    # Слепок значений тегов до теста (для отката и сравнения до/после)
    snapshot_before: Dict[str, Optional[TagValue]]
    # Текущее значение плотности точки измерения
    ro_before: Optional[float]
    # Текущая высотная отметка точки измерения
    height_before: Optional[float]
    # Текущее давление точки измерения (для промежуточных ожиданий пересчетов)
    press_before: Optional[float]
    # Текущая ручная высотная отметка точки измерения (для промежуточных ожиданий пересчетов)
    height_correction_before: Optional[float]


@pytest.fixture
def hmi() -> Iterator[HmiClient]:
    """Клиент записи и чтения значений тегов."""
    client = HmiClient(HmiClientConfig.from_env())
    yield client


@pytest.fixture
def hotlink() -> Iterator[HotlinkClient]:
    """Клиент подписок и записи значений тегов по websocket."""
    client = HotlinkClient()
    client.connect()
    try:
        yield client
    finally:
        client.close()


@pytest.fixture
def case_context(hotlink: HotlinkClient, request: pytest.FixtureRequest) -> Iterator[CaseContext]:
    """Тестовый контекст: слепок и входы до теста, слепок и откат после."""
    config: Any = request.getfixturevalue("config")
    tags = helpers.watched_tags(config)
    with allure.step("Подписка на теги теста"):
        hotlink.subscribe(tags)
    with allure.step("Слепок исходного состояния тегов"):
        snapshot_before = helpers.take_snapshot(hotlink, tags)
        allure.attach(
            helpers.format_snapshot_text(snapshot_before),
            name="Слепок до теста",
            attachment_type=allure.attachment_type.TEXT,
        )
    with allure.step("Чтение текущих значений плотности и высотной отметки"):
        ro_tag = helpers.tag(config.object_tag, head_calc_const.ATTR_RO)
        height_tag = helpers.tag(config.object_tag, head_calc_const.ATTR_HEIGHT)
        ro_record = hotlink.wait_value(ro_tag, timeout_s=config.wait_timeout_s)
        height_record = hotlink.wait_value(height_tag, timeout_s=config.wait_timeout_s)
        ro_before = helpers.as_float(ro_record.value)
        height_before = helpers.as_float(height_record.value)
        # Давление и ручная высотная отметка нужны для промежуточных ожиданий пересчетов
        press_before = helpers.snapshot_value(
            snapshot_before, helpers.tag(config.object_tag, head_calc_const.ATTR_PRESS)
        )
        height_correction_before = helpers.snapshot_value(
            snapshot_before, helpers.tag(config.object_tag, head_calc_const.ATTR_HEIGHT_CORRECTION)
        )
        StepCheck("Плотность точки измерения должна быть доступна для расчета", "Ro").actual(ro_before).is_not_none()
        StepCheck("Высотная отметка точки измерения должна быть доступна для расчета", "Height").actual(
            height_before
        ).is_not_none()
    yield CaseContext(
        snapshot_before=snapshot_before,
        ro_before=ro_before,
        height_before=height_before,
        press_before=press_before,
        height_correction_before=height_correction_before,
    )
    try:
        with allure.step("Слепок итогового состояния тегов"):
            snapshot_after = helpers.take_snapshot(hotlink, tags)
            allure.attach(
                helpers.format_snapshot_text(snapshot_after),
                name="Слепок после теста",
                attachment_type=allure.attachment_type.TEXT,
            )
    finally:
        with allure.step("Восстановление значений тегов после теста"):
            helpers.restore_snapshot(hotlink, snapshot_before)
