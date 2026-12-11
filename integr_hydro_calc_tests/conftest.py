"""Conftest интеграционных тестов hydro-calculation.

Создает клиенты стенда и восстанавливает состояние тегов после каждого
теста по снапшоту, который сценарий регистрирует в реестре состояний.
"""

from __future__ import annotations

from typing import Any, Iterator

import pytest
from sdku_test_tools.clients.hmi_client import HmiClient, HmiClientConfig
from sdku_test_tools.clients.ws_client import HotlinkClient

from utils.helpers.head_calc_helpers import TAG_STATE_REGISTRY, restore_snapshot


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


@pytest.fixture(autouse=True)
def restore_tag_state(hotlink: HotlinkClient, request: pytest.FixtureRequest) -> Iterator[None]:
    """Восстанавливает значения тегов после теста"""
    yield
    config: Any = None
    try:
        config = request.getfixturevalue("config")
    except pytest.FixtureLookupError:
        config = None
    key = getattr(config, "config_name", None)
    if key:
        snapshot = TAG_STATE_REGISTRY.take(key)
        if snapshot:
            restore_snapshot(hotlink, snapshot)
