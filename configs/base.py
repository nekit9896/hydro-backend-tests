"""Базовые сущности конфиг-движка: конфиги тестов, действия, точки контроля"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any, Optional, Tuple

CONFIG_NAME_PATTERN = re.compile(r"^[a-z][a-z0-9_]*$")
"""config_name конфига теста уникален среди всех конфигов."""

CASE_ID_PATTERN = re.compile(r"^HY-(CALC|HIST|SYS)-\d{3}$")
"""ID кейса каталога тест-планов: HY-CALC-NNN / HY-HIST-NNN / HY-SYS-NNN."""

CHECK_CHANNELS: Tuple[str, ...] = ("rest", "ws")
"""Каналы проверки точек контроля (расширяемо: Kafka, алармы - позже)."""


@dataclass(frozen=True)
class Action:
    """Базовый тип действия сетапа; новые действия - наследники этого класса."""


@dataclass(frozen=True)
class WriteTag(Action):
    """Разовая запись значения тега (запуск расчёта бэкендом), далее ожидание."""

    tag: str = ""
    value: Any = None
    invalid: bool = False

    def __post_init__(self) -> None:
        """Проверяет, что тег задан."""
        if not self.tag:
            raise ValueError("WriteTag: tag не может быть пустым")


@dataclass(frozen=True)
class TimedValue:
    """Шаг имитации: значение, удерживаемое duration_s секунд."""

    value: Any = None
    duration_s: float = 0.0

    def __post_init__(self) -> None:
        """Проверяет положительную длительность шага."""
        if self.duration_s <= 0:
            raise ValueError(f"TimedValue: duration_s должен быть > 0, получено {self.duration_s}")


@dataclass(frozen=True)
class ImitateTimeline(Action):
    """Имитация значения тега во времени: удержание и/или динамика по шагам."""

    tag: str = ""
    steps: Tuple[TimedValue, ...] = ()
    resend_interval_s: Optional[float] = None

    def __post_init__(self) -> None:
        """Проверяет тег, непустой список шагов и интервал переотправки."""
        if not self.tag:
            raise ValueError("ImitateTimeline: tag не может быть пустым")
        if not self.steps:
            raise ValueError("ImitateTimeline: steps не может быть пустым")
        if self.resend_interval_s is not None and self.resend_interval_s <= 0:
            raise ValueError(f"ImitateTimeline: resend_interval_s должен быть > 0, получено {self.resend_interval_s}")


@dataclass(frozen=True)
class ExpectedResult:
    """Базовая точка контроля; новые типы точек - наследники этого класса."""

    timeout_s: Optional[float] = field(default=None, kw_only=True)

    def __post_init__(self) -> None:
        """Проверяет таймаут точки контроля."""
        if self.timeout_s is not None and self.timeout_s <= 0:
            raise ValueError(f"ExpectedResult: timeout_s должен быть > 0, получено {self.timeout_s}")


@dataclass(frozen=True)
class ExpectedTagValue(ExpectedResult):
    """Ожидаемое значение тега: REST (HmiClient.get/history) или WS (HotlinkClient)."""

    tag: str = ""
    value: Any = None
    channel: str = "rest"

    def __post_init__(self) -> None:
        """Проверяет тег и канал проверки"""
        super().__post_init__()
        if not self.tag:
            raise ValueError("ExpectedTagValue: tag не может быть пустым")
        if self.channel not in CHECK_CHANNELS:
            raise ValueError(
                f"ExpectedTagValue: channel должен быть одним из {CHECK_CHANNELS}, получено {self.channel!r}"
            )


@dataclass(frozen=True)
class ExpectedTagChange(ExpectedResult):
    """Ожидаемое изменение тега"""

    tag: str = ""
    channel: str = "rest"

    def __post_init__(self) -> None:
        """Проверяет тег и канал проверки"""
        super().__post_init__()
        if not self.tag:
            raise ValueError("ExpectedTagChange: tag не может быть пустым")
        if self.channel not in CHECK_CHANNELS:
            raise ValueError(
                f"ExpectedTagChange: channel должен быть одним из {CHECK_CHANNELS}, получено {self.channel!r}"
            )


@dataclass(frozen=True)
class BaseCaseConfig:
    """Базовый конфиг теста; конкретные конфиги - наследники со своими полями.

    Один объект *_CONFIG = один независимый прогон проверки со своими данными.
    Кейс каталога (case_conflu) может группировать несколько тестов и конфигов.
    """

    config_name: str
    case_conflu: Tuple[str, ...]
    description: str
    # Имя проверяемого алгоритма сервиса hydro-calculation; попадает в тег и название теста в отчете
    algorithm: str = ""
    title: str = ""
    # Полный тег объекта-исполнителя проверки, пример TNSVHYDRO:PRNK_LU_555_ZDV_75-Pin
    object_tag: str = ""
    actions: Tuple[Action, ...] = ()
    expected: Tuple[ExpectedResult, ...] = ()
    wait_timeout_s: Optional[float] = None
    skip_reason: Optional[str] = None
    # Текст блока "Дополнительная информация: …" для отчета: расхождения ТЗ и кода
    additional_info: str = ""

    def __post_init__(self) -> None:
        """Проверяет config_name, case_conflu, description и wait_timeout_s."""
        if not CONFIG_NAME_PATTERN.match(self.config_name or ""):
            raise ValueError(
                f"BaseCaseConfig: config_name должен быть snake_case ({CONFIG_NAME_PATTERN.pattern}), "
                f"получено {self.config_name!r}"
            )
        if not self.case_conflu:
            raise ValueError("BaseCaseConfig: case_conflu не может быть пустым")
        for case_id in self.case_conflu:
            if not CASE_ID_PATTERN.match(case_id):
                raise ValueError(f"BaseCaseConfig: неверный формат ID кейса {case_id!r} ({CASE_ID_PATTERN.pattern})")
        if not self.description:
            raise ValueError("BaseCaseConfig: description не может быть пустым")
        if self.wait_timeout_s is not None and self.wait_timeout_s <= 0:
            raise ValueError(f"BaseCaseConfig: wait_timeout_s должен быть > 0, получено {self.wait_timeout_s}")
