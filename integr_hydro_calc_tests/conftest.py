"""Conftest интеграционных тестов hydro-calculation.

Создает клиенты стенда и фикстуру тестового контекста: слепок тегов до
теста, чтение входных значений, финальный слепок и восстановление значений после теста.
"""

from __future__ import annotations

import time
from dataclasses import dataclass
from typing import Any, Dict, Iterator, Optional, Tuple

import allure
import pytest
import requests
from sdku_test_tools.clients.hmi_client import HmiClient, HmiClientConfig
from sdku_test_tools.clients.http_client import HttpClient
from sdku_test_tools.clients.ws_client import HotlinkClient
from sdku_test_tools.fixtures.waiters import wait_until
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


@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_makereport(item: pytest.Item, call: pytest.CallInfo) -> Iterator[None]:
    """Запоминает отчет фазы теста на узле: по нему фикстура печатает слепки только при падении."""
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


def _print_snapshots(
    node: pytest.Item,
    snapshot_before: Dict[str, Optional[TagValue]],
    snapshot_after: Optional[Dict[str, Optional[TagValue]]],
) -> None:
    """Печатает слепки до и после теста в stdout: при падении они попадают в лог пайпа."""
    print(f"Тест упал: {node.nodeid}")
    print("Слепок до теста:")
    print(helpers.format_snapshot_text(snapshot_before))
    print("Слепок после теста:")
    if snapshot_after is None:
        print("Слепок после теста не снят")
    else:
        print(helpers.format_snapshot_text(snapshot_after))


def _create_hmi_client() -> Tuple[HmiClient, requests.Session]:
    """Создает HMI-клиент и его HTTP-сессию, чтобы закрыть сессию после прогона."""
    config = HmiClientConfig.from_env()
    http_session = requests.Session()
    http_client = HttpClient(config.base_url, timeout_s=config.timeout_s, session=http_session)
    return HmiClient(config, http_client=http_client), http_session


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
def stabilize_dens_time(env: bool) -> Iterator[None]:
    """Стабилизирует время жизни плотности LuRoDistribAlg на сессию и возвращает исходное значение.

    Плановый пересчет плотности раз в n секунд не должен перезаписывать
    невалидную плотность, которую ждут тесты. Перед тестами DensTime
    увеличивается, после сессии возвращается исходное значение.
    """
    client, http_session = _create_hmi_client()
    dens_time_tag = helpers.tag(head_calc_const.LU_TAG, head_calc_const.ATTR_DENS_TIME)
    original_value: Optional[Any] = None
    try:
        with allure.step("Стабилизация времени жизни плотности LuRoDistribAlg на сессию тестов"):
            original_record = client.get(dens_time_tag)
            original_dens_time = helpers.snapshot_value({dens_time_tag: original_record}, dens_time_tag)
            StepCheck(
                "Исходное время жизни плотности должно быть валидным числовым значением",
                "DensTime",
            ).actual(original_dens_time).is_not_none()
            target_dens_time = helpers.stabilized_dens_time(original_dens_time)
            original_value = original_record.value
            client.set(dens_time_tag, target_dens_time, invalid=False)
            applied_record = client.get(dens_time_tag)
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
            if original_value is not None:
                with allure.step("Восстановление исходного времени жизни плотности после сессии тестов"):
                    client.set(dens_time_tag, original_value, invalid=False)
        finally:
            http_session.close()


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
        # Подготовка упала уже после слепка до теста: печатаем его в лог пайпа
        _print_snapshots(request.node, snapshot_before, None)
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
                _print_snapshots(request.node, snapshot_before, snapshot_after)
        finally:
            with allure.step("Восстановление значений тегов после теста"):
                helpers.restore_snapshot(hotlink, snapshot_before)
