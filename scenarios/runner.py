"""Сценарий-раннер: исполнение действий конфига и подтверждение точек контроля.

Общие механики тестирования алгоритмов: конфиг описывает действия (WriteTag, ImitateTimeline) и
ожидаемые результаты (ExpectedTagValue, ExpectedTagChange) - раннер исполняет
их значениями из конфига. Сценарии тестов алгоритмов оборачивают вызовы в allure-шаги и
добавляют доменные проверки. Ожидания - polling; таймаут - WaitTimeoutError с описанием неподтверждённой точки контроля.
"""

from __future__ import annotations

import asyncio
import time
from typing import Any, Callable, Iterable, Optional

from sdku_test_tools.clients.hmi_client import HmiClient
from sdku_test_tools.clients.ws_client import HotlinkClient
from sdku_test_tools.utils.errors import WaitTimeoutError
from sdku_test_tools.utils.logging import get_logger
from sdku_test_tools.utils.records import normalize_value

from configs.base import ExpectedResult, ExpectedTagChange, ExpectedTagValue, ImitateTimeline, TimedValue, WriteTag
from constants.timeouts import CHECK_POLL_INTERVAL_S, DEFAULT_WAIT_TIMEOUT_S

logger = get_logger(__name__)


async def run_case(
    config: Any,
    *,
    hmi: HmiClient,
    hotlink: Optional[HotlinkClient] = None,
) -> None:
    """Исполняет действия конфига и подтверждает его точки контроля."""
    await execute_actions(config.actions, hmi=hmi, hotlink=hotlink)
    await verify_expected(config.expected, hmi=hmi, hotlink=hotlink, default_timeout_s=config.wait_timeout_s)


async def execute_actions(
    actions: Iterable[Any],
    *,
    hmi: HmiClient,
    hotlink: Optional[HotlinkClient] = None,
) -> None:
    """Исполняет действия конфига последовательно (порядок = порядок в конфиге)."""
    for action in actions:
        await execute_action(action, hmi=hmi, hotlink=hotlink)


async def execute_action(
    action: Any,
    *,
    hmi: HmiClient,
    hotlink: Optional[HotlinkClient] = None,
) -> None:
    """Исполняет одно действие: разовую запись тега либо имитацию во времени."""
    if isinstance(action, WriteTag):
        logger.info("Действие WriteTag", tag=action.tag, value=action.value)
        hmi.set(action.tag, action.value)
        return
    if isinstance(action, ImitateTimeline):
        await _imitate_timeline(action, hmi=hmi)
        return
    raise TypeError(f"Неизвестный тип действия: {type(action).__name__}")


async def verify_expected(
    expected: Iterable[ExpectedResult],
    *,
    hmi: HmiClient,
    hotlink: Optional[HotlinkClient] = None,
    default_timeout_s: Optional[float] = None,
) -> None:
    """Подтверждает точки контроля последовательно; таймаут - WaitTimeoutError."""
    base_timeout_s = default_timeout_s if default_timeout_s is not None else DEFAULT_WAIT_TIMEOUT_S
    for point in expected:
        timeout_s = point.timeout_s if point.timeout_s is not None else base_timeout_s
        await _verify_point(point, timeout_s=timeout_s, hmi=hmi, hotlink=hotlink)


async def await_tag_value(
    tag: str,
    value: Any,
    *,
    channel: str,
    hmi: HmiClient,
    hotlink: Optional[HotlinkClient],
    timeout_s: float,
) -> None:
    """Ждёт значение тега на канале.

    WS-канал опирается на активную подписку (сценарий подписывается до действий);
    polling не блокирует event loop - допустима параллельная имитация.
    """

    def _condition() -> bool:
        current = _read_value(tag, channel=channel, hmi=hmi, hotlink=hotlink)
        return current is not None and normalize_value(current) == normalize_value(value)

    await _wait_until_async(_condition, timeout_s, f"тег {tag} == {normalize_value(value)!r} ({channel})")


async def await_tag_change(
    tag: str,
    *,
    channel: str,
    hmi: HmiClient,
    hotlink: Optional[HotlinkClient],
    timeout_s: float,
) -> None:
    """Ждёт изменения тега относительно значения на момент вызова."""

    baseline = _read_value(tag, channel=channel, hmi=hmi, hotlink=hotlink)

    def _condition() -> bool:
        current = _read_value(tag, channel=channel, hmi=hmi, hotlink=hotlink)
        return current is not None and normalize_value(current) != normalize_value(baseline)

    await _wait_until_async(_condition, timeout_s, f"изменение тега {tag} ({channel})")


async def _imitate_timeline(action: ImitateTimeline, *, hmi: HmiClient) -> None:
    """Имитирует шаги timeline: значение удерживается duration_s с переотправкой."""
    logger.info("Действие ImitateTimeline", tag=action.tag, steps=len(action.steps))
    for step in action.steps:
        await _hold_value(hmi, action.tag, step, resend_interval_s=action.resend_interval_s)


async def _hold_value(
    hmi: HmiClient,
    tag: str,
    step: TimedValue,
    *,
    resend_interval_s: Optional[float],
) -> None:
    """Держит значение шага duration_s; resend_interval_s > 0 - переотправка каждые N с."""
    deadline = time.monotonic() + step.duration_s
    while True:
        hmi.set(tag, step.value)
        remaining_s = deadline - time.monotonic()
        if remaining_s <= 0:
            return
        await asyncio.sleep(min(resend_interval_s, remaining_s) if resend_interval_s else remaining_s)


async def _verify_point(
    point: ExpectedResult,
    *,
    timeout_s: float,
    hmi: HmiClient,
    hotlink: Optional[HotlinkClient],
) -> None:
    """Подтверждает одну точку контроля по её типу."""
    if isinstance(point, ExpectedTagValue):
        await await_tag_value(
            point.tag, point.value, channel=point.channel, hmi=hmi, hotlink=hotlink, timeout_s=timeout_s
        )
        return
    if isinstance(point, ExpectedTagChange):
        await await_tag_change(point.tag, channel=point.channel, hmi=hmi, hotlink=hotlink, timeout_s=timeout_s)
        return
    raise TypeError(f"Неизвестный тип точки контроля: {type(point).__name__}")


def _read_value(
    tag: str,
    *,
    channel: str,
    hmi: HmiClient,
    hotlink: Optional[HotlinkClient],
) -> Optional[Any]:
    """Читает текущее значение тега на канале; ws требует подписки."""
    if channel == "rest":
        record = hmi.get(tag)
        return record.value
    if hotlink is None:
        raise ValueError(f"Канал {channel!r} требует hotlink-клиент с активной подпиской")
    record = hotlink.last_value(tag)
    return record.value if record is not None else None


async def _wait_until_async(condition: Callable[[], bool], timeout_s: float, description: str) -> None:
    """Polling-ожидание условия: таймаут - WaitTimeoutError с описанием."""
    deadline = time.monotonic() + timeout_s
    while True:
        if condition():
            return
        remaining_s = deadline - time.monotonic()
        if remaining_s <= 0:
            raise WaitTimeoutError(
                f"Точка контроля не подтверждена за {timeout_s} с: {description}",
                context={"timeout_s": timeout_s, "description": description},
            )
        await asyncio.sleep(min(CHECK_POLL_INTERVAL_S, remaining_s))
