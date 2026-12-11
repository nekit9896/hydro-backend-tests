"""Conftest интеграционных тестов hydro-calculation.

Создает клиенты стенда и фикстуру тестового контекста: слепок тегов до
теста, чтение входных значений, финальный слепок и восстановление значений после теста.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, Iterator

import allure
import pytest
from assertpy import assert_that
from sdku_test_tools.clients.hmi_client import HmiClient, HmiClientConfig
from sdku_test_tools.clients.ws_client import HotlinkClient

from utils.helpers.head_calc_helpers import calc_input_tags, restore_snapshot, take_snapshot, watched_tags


@dataclass
class CaseContext:
    """Данные теста, подготовленные до его действий."""

    # Слепок значений тегов до теста (для отката и сравнения до/после)
    snapshot_before: Dict[str, Dict[str, Any]]
    # Текущее значение плотности точки измерения
    ro_before: Any
    # Текущая высотная отметка точки измерения
    height_before: Any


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
    tags = watched_tags(config.object_tag, config.actions)
    with allure.step("Слепок исходного состояния тегов"):
        snapshot_before = take_snapshot(hotlink, tags)
        allure.attach(str(snapshot_before), name="Слепок до теста", attachment_type=allure.attachment_type.JSON)
    with allure.step("Чтение текущих значений плотности и высотной отметки"):
        ro_before = hotlink.wait_value(calc_input_tags(config.object_tag)[0], timeout_s=config.wait_timeout_s).value
        height_before = hotlink.wait_value(calc_input_tags(config.object_tag)[1], timeout_s=config.wait_timeout_s).value
        assert_that(ro_before).described_as("Плотность точки измерения должна быть доступна для расчета").is_not_none()
        assert_that(height_before).described_as(
            "Высотная отметка точки измерения должна быть доступна для расчета"
        ).is_not_none()
    yield CaseContext(snapshot_before=snapshot_before, ro_before=ro_before, height_before=height_before)
    with allure.step("Слепок итогового состояния тегов"):
        snapshot_after = take_snapshot(hotlink, tags)
        allure.attach(str(snapshot_after), name="Слепок после теста", attachment_type=allure.attachment_type.JSON)
    with allure.step("Восстановление значений тегов после теста"):
        restore_snapshot(hotlink, snapshot_before)
