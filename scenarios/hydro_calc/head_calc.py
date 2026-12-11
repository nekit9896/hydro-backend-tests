"""Сценарии проверки расчета напора в точке измерения давления.

Сценарий проверяет формулу расчета напора сервиса hydro-calculation:

    Head = (Press / Ro) * 101970 + Height

Сценарий читает текущие плотность и высотную отметку точки измерения,
записывает новое давление и проверяет, что напор пересчитался по формуле.
Восстановление давления после теста выполняет conftest.
"""

from __future__ import annotations

import allure
from assertpy import assert_that

from sdku_test_tools.clients.hmi_client import HmiClient
from sdku_test_tools.clients.ws_client import HotlinkClient
from sdku_test_tools.utils.logging import get_logger

from constants.head_calc import ABS_TOLERANCE_M
from models.head_calc import HeadCalcCase, HeadDeltaScheduleCase
from utils.helpers.asserts import SoftAssertions, StepCheck
from utils.helpers.head_calc_helpers import (
    TAG_STATE_REGISTRY,
    delta_schedule_tags,
    expected_delta_head,
    expected_head,
    head_tags,
    tag,
    take_snapshot,
)
from constants.head_calc import (
    ATTR_HEAD,
    ATTR_HEIGHT,
    ATTR_PRESS,
    ATTR_RO,
    ATTR_RO_SCHEDULE,
    ATTR_HEAD_DELTA_SCHEDULE_MAX,
    ATTR_HEAD_DELTA_SCHEDULE_MIN,
    ATTR_HEAD_DELTA_SCHEDULE_RANGE_MAX,
    ATTR_HEAD_DELTA_SCHEDULE_RANGE_MIN,
    ATTR_PRESS_DELTA_SCHEDULE_MAX,
    ATTR_PRESS_DELTA_SCHEDULE_MIN,
    ATTR_PRESS_DELTA_SCHEDULE_RANGE_MAX,
    ATTR_PRESS_DELTA_SCHEDULE_RANGE_MIN,
)

logger = get_logger(__name__)


def run_head_calc_check(case: HeadCalcCase, *, hmi: HmiClient, hotlink: HotlinkClient) -> None:
    """Проверяет, что сервис hydro-calculation пересчитывает напор по давлению.

    Тест читает текущие плотность и высотную отметку точки измерения, записывает
    новое давление и проверяет, что напор изменился по формуле
    Head = (Press / Ro) * 101970 + Height.
    """
    tags = head_tags(case.kip_tag)
    press_tag = tag(case.kip_tag, ATTR_PRESS)
    ro_tag = tag(case.kip_tag, ATTR_RO)
    height_tag = tag(case.kip_tag, ATTR_HEIGHT)
    head_tag = tag(case.kip_tag, ATTR_HEAD)

    with allure.step("Слепок исходного состояния тегов"):
        snapshot = take_snapshot(hotlink, tags)
        TAG_STATE_REGISTRY.register(case.config_name, snapshot)
        allure.attach(str(snapshot), name="Слепок до теста", attachment_type=allure.attachment_type.JSON)

    with allure.step("Чтение текущих значений плотности и высотной отметки"):
        ro_value = hotlink.wait_value(ro_tag, timeout_s=case.wait_timeout_s).value
        height_value = hotlink.wait_value(height_tag, timeout_s=case.wait_timeout_s).value
        assert_that(ro_value).described_as("Плотность точки измерения должна быть доступна для расчета").is_not_none()
        assert_that(height_value).described_as(
            "Высотная отметка точки измерения должна быть доступна для расчета"
        ).is_not_none()

    with allure.step("Запись нового давления (запускает расчет напора)"):
        hotlink.tag_set([{"tag": press_tag, "data": {"value": case.press_value, "invalid": False}}])

    with allure.step("Ожидание пересчета напора"):
        head_value = hotlink.wait_value(head_tag, timeout_s=case.wait_timeout_s)
        assert_that(head_value).described_as("Сервис должен вернуть расчетный напор").is_not_none()

    with allure.step("Проверка расчета напора"):
        expected = expected_head(case.press_value, ro_value, height_value)
        logger.info(
            "Ожидаемый напор: давление=%s, плотность=%s, высота=%s -> напор=%s",
            case.press_value,
            ro_value,
            height_value,
            expected,
        )
        with SoftAssertions() as soft:
            StepCheck(
                "Расчетный напор должен совпадать с формулой от текущих значений стенда", "Head", failures=soft
            ).actual(head_value.value).is_close_to(expected, ABS_TOLERANCE_M)
            press_back = hotlink.last_value(press_tag)
            StepCheck("Записанное давление должно быть подтверждено", "Press", failures=soft).actual(
                press_back.value if press_back else None
            ).is_close_to(case.press_value, 1e-6)

    with allure.step("Слепок итогового состояния тегов"):
        snapshot_after = take_snapshot(hotlink, tags)
        allure.attach(str(snapshot_after), name="Слепок после теста", attachment_type=allure.attachment_type.JSON)


def run_head_delta_schedule_check(case: HeadDeltaScheduleCase, *, hmi: HmiClient, hotlink: HotlinkClient) -> None:
    """Проверяет, что сервис hydro-calculation пересчитывает плановые отклонения напора.

    Тест записывает плановые отклонения давления и проверяет, что отклонения
    напора пересчитались по формуле HeadDelta = (PressDelta / Ro) * 101970.
    """
    delta_tags = [
        tag(case.kip_tag, ATTR_PRESS_DELTA_SCHEDULE_MAX),
        tag(case.kip_tag, ATTR_PRESS_DELTA_SCHEDULE_MIN),
        tag(case.kip_tag, ATTR_PRESS_DELTA_SCHEDULE_RANGE_MAX),
        tag(case.kip_tag, ATTR_PRESS_DELTA_SCHEDULE_RANGE_MIN),
    ]
    head_tags_list = [
        tag(case.kip_tag, ATTR_HEAD_DELTA_SCHEDULE_MAX),
        tag(case.kip_tag, ATTR_HEAD_DELTA_SCHEDULE_MIN),
        tag(case.kip_tag, ATTR_HEAD_DELTA_SCHEDULE_RANGE_MAX),
        tag(case.kip_tag, ATTR_HEAD_DELTA_SCHEDULE_RANGE_MIN),
    ]
    ro_tag = tag(case.kip_tag, ATTR_RO)
    all_tags = [ro_tag, tag(case.kip_tag, ATTR_RO_SCHEDULE)] + delta_tags + head_tags_list

    with allure.step("Слепок исходного состояния тегов"):
        snapshot = take_snapshot(hotlink, all_tags)
        TAG_STATE_REGISTRY.register(case.config_name, snapshot)
        allure.attach(str(snapshot), name="Слепок до теста", attachment_type=allure.attachment_type.JSON)

    with allure.step("Чтение текущей плотности точки измерения"):
        ro_value = hotlink.wait_value(ro_tag, timeout_s=case.wait_timeout_s).value
        assert_that(ro_value).described_as("Плотность точки измерения должна быть доступна для расчета").is_not_none()

    with allure.step("Запись плановых отклонений давления (запускает расчет отклонений напора)"):
        hotlink.tag_set(
            [
                {"tag": delta_tags[0], "data": {"value": case.d_press_max, "invalid": False}},
                {"tag": delta_tags[1], "data": {"value": case.d_press_min, "invalid": False}},
                {"tag": delta_tags[2], "data": {"value": case.d_press_range_max, "invalid": False}},
                {"tag": delta_tags[3], "data": {"value": case.d_press_range_min, "invalid": False}},
            ]
        )

    with allure.step("Ожидание пересчета и проверка формулы отклонений напора"):
        with SoftAssertions() as soft:
            for check_step, head_tag, delta in [
                (
                    "Верхнее плановое отклонение напора пересчитывается из отклонения давления",
                    head_tags_list[0],
                    case.d_press_max,
                ),
                (
                    "Нижнее плановое отклонение напора пересчитывается из отклонения давления",
                    head_tags_list[1],
                    case.d_press_min,
                ),
                (
                    "Максимальное плановое отклонение напора пересчитывается из отклонения давления",
                    head_tags_list[2],
                    case.d_press_range_max,
                ),
                (
                    "Минимальное плановое отклонение напора пересчитывается из отклонения давления",
                    head_tags_list[3],
                    case.d_press_range_min,
                ),
            ]:
                expected = expected_delta_head(delta, ro_value)
                got = hotlink.wait_value(head_tag, timeout_s=case.wait_timeout_s)
                StepCheck(check_step, head_tag, failures=soft).actual(got.value if got else None).is_close_to(
                    expected, ABS_TOLERANCE_M
                )

    with allure.step("Слепок итогового состояния тегов"):
        snapshot_after = take_snapshot(hotlink, all_tags)
        allure.attach(str(snapshot_after), name="Слепок после теста", attachment_type=allure.attachment_type.JSON)
