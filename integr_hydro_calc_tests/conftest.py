"""Conftest интеграционных тестов hydro-calculation.

Создает клиенты стенда и фикстуру тестового контекста: слепок тегов до
теста, чтение входных значений, финальный слепок и восстановление значений после теста.
"""

from __future__ import annotations

import time
from dataclasses import dataclass
from typing import Any, Dict, Iterator, Optional

import allure
import pytest
from sdku_test_tools.clients.hmi_client import HmiClient, HmiClientConfig
from sdku_test_tools.clients.ws_client import HotlinkClient
from sdku_test_tools.fixtures.waiters import wait_until
from sdku_test_tools.utils.logging import get_logger
from sdku_test_tools.utils.records import TagValue

from constants import head_calc as head_calc_const
from constants import timeouts as timeouts_const
from utils.helpers import head_calc_helpers as helpers
from utils.helpers.asserts import StepCheck

logger = get_logger(__name__)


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


@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_makereport(item: pytest.Item, call: pytest.CallInfo) -> Iterator[None]:
    """Запоминает отчет фазы теста на узле: по нему фикстура логирует слепки только при падении."""
    outcome = yield
    report = outcome.get_result()
    setattr(item, f"rep_{report.when}", report)


def _has_failed_report(node: pytest.Item) -> bool:
    """Падал ли тест при подготовке или выполнении"""
    for phase in ("setup", "call"):
        report: Optional[pytest.TestReport] = getattr(node, f"rep_{phase}", None)
        if report is not None and report.failed:
            return True
    return False


def _log_snapshots(
    node: pytest.Item,
    snapshot_before: Dict[str, Optional[TagValue]],
    snapshot_after: Optional[Dict[str, Optional[TagValue]]],
) -> None:
    """Логирует слепки до и после теста: при падении они попадают в лог пайпа."""
    snapshot_after_text = (
        "Слепок после теста не снят" if snapshot_after is None else helpers.format_snapshot_text(snapshot_after)
    )
    snapshot_log_message = "\n".join(
        [
            f"Тест упал: {node.nodeid}",
            "Слепок до теста:",
            helpers.format_snapshot_text(snapshot_before),
            "Слепок после теста:",
            snapshot_after_text,
        ]
    )
    logger.info(snapshot_log_message)


def _write_dens_time(hotlink: HotlinkClient, dens_time_tag: str, value: Any, *, invalid: bool) -> None:
    """Записывает время жизни плотности в тег по websocket."""
    hotlink.tag_set([{"tag": dens_time_tag, "data": {"value": value, "invalid": invalid}}])


def _wait_dens_time_settle() -> None:
    """Ждет завершения прежнего секундного тика LuRoDistribAlg после записи DensTime."""
    deadline = time.monotonic() + head_calc_const.DENS_TIME_SETTLE_S
    wait_until(
        lambda: time.monotonic() >= deadline,
        timeout_s=head_calc_const.DENS_TIME_SETTLE_S,
        poll_interval_s=head_calc_const.DENS_TIME_SETTLE_POLL_S,
        description="завершение прежнего тика пересчета плотности",
    )


@pytest.fixture(scope="session", autouse=True)
def stabilize_dens_time(apply_default_tag_values: None) -> Iterator[None]:
    """Стабилизирует время жизни плотности LuRoDistribAlg на сессию и возвращает исходное значение.

    Плановый пересчет плотности раз в n секунд не должен перезаписывать
    невалидную плотность, которую ждут тесты. Перед тестами DensTime
    увеличивается, после сессии возвращается исходное значение.
    """
    timeout_s = timeouts_const.DEFAULT_WAIT_TIMEOUT_S
    client = HotlinkClient(wait_timeout_s=timeout_s)
    client.connect()
    dens_time_tag = helpers.tag(head_calc_const.LU_TAG, head_calc_const.ATTR_DENS_TIME)
    original_record: Optional[TagValue] = None
    original_dens_time: Optional[float] = None
    try:
        with allure.step("Стабилизация времени жизни плотности LuRoDistribAlg на сессию тестов"):
            client.subscribe([dens_time_tag], timeout_s=timeout_s)
            original_record = client.wait_value(dens_time_tag, timeout_s=timeout_s)
            original_dens_time = helpers.snapshot_value({dens_time_tag: original_record}, dens_time_tag)
            StepCheck(
                "Исходное время жизни плотности должно быть валидным числовым значением",
                "DensTime",
            ).actual(original_dens_time).is_not_none()
            target_dens_time = helpers.stabilized_dens_time(original_dens_time)
            client.mark_wait_start()
            _write_dens_time(client, dens_time_tag, target_dens_time, invalid=False)
            applied_record = client.wait_value(dens_time_tag, timeout_s=timeout_s)
            applied_dens_time = helpers.snapshot_value({dens_time_tag: applied_record}, dens_time_tag)
            StepCheck(
                "Время жизни плотности должно быть применено на время сессии тестов",
                "DensTime",
            ).actual(applied_dens_time).is_not_none()
            StepCheck(
                "Время жизни плотности должно равняться целевому значению",
                "DensTime",
            ).actual(
                applied_dens_time
            ).equal_to(target_dens_time)
            _wait_dens_time_settle()
        yield
    finally:
        try:
            if original_record is not None and original_dens_time is not None:
                with allure.step("Восстановление исходного времени жизни плотности после сессии тестов"):
                    _write_dens_time(
                        client,
                        dens_time_tag,
                        original_record.value,
                        invalid=bool(original_record.invalid),
                    )
        finally:
            client.close()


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
    try:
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
            StepCheck("Плотность точки измерения должна быть доступна для расчета", "Ro").actual(
                ro_before
            ).is_not_none()
            StepCheck("Высотная отметка точки измерения должна быть доступна для расчета", "Height").actual(
                height_before
            ).is_not_none()
        context = CaseContext(
            snapshot_before=snapshot_before,
            ro_before=ro_before,
            height_before=height_before,
            press_before=press_before,
            height_correction_before=height_correction_before,
        )
    except Exception:
        # Подготовка упала уже после слепка до теста: логируем его в лог пайпа
        _log_snapshots(request.node, snapshot_before, None)
        raise
    yield context

    snapshot_after: Optional[Dict[str, Optional[TagValue]]] = None
    try:
        with allure.step("Слепок итогового состояния тегов"):
            snapshot_after = helpers.take_snapshot(hotlink, tags)
            allure.attach(
                helpers.format_snapshot_text(snapshot_after),
                name="Слепок после теста",
                attachment_type=allure.attachment_type.TEXT,
            )
    finally:
        try:
            if _has_failed_report(request.node):
                _log_snapshots(request.node, snapshot_before, snapshot_after)
        finally:
            with allure.step("Восстановление значений тегов после теста"):
                helpers.restore_snapshot(hotlink, snapshot_before)
