"""Модели проверок расчета напора на объектах типа KIP."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, Optional, Tuple

from sdku_test_tools.utils.records import TagValue

from configs.base import BaseCaseConfig, WriteTag
from models.tnsvhydro_kip_objects import KipObject


@dataclass(frozen=True)
class HeadCalcCase(KipObject, BaseCaseConfig):
    """Проверка расчета напора: записываем давление и сверяем напор с формулой."""

    # Ожидание теста: расчетный напор становится невалидным
    expected_head_invalid: bool = False


@dataclass(frozen=True)
class DeltaScheduleCheck:
    """Описание одной проверки планового отклонения напора: вход, результат и текст шага в отчете."""

    # Описание проверки: что пересчитывается и из чего
    check_step: str
    # Путь атрибута планового отклонения напора (результат расчета)
    head_attr: str
    # Путь атрибута планового отклонения давления (вход расчета)
    press_attr: str
    # Отклонение давления, записываемое действием теста
    press_delta: Optional[float]


@dataclass(frozen=True)
class RecalcCheck:
    """Ожидание одного пересчета после записи теста: ожидаемое значение и текст шага в отчете."""

    # Текст шага проверки в отчете
    check_step: str
    # Текст шага проверки наличия состояния - для ожидаемой невалидности пересчета и отсутствия значения
    state_check_step: str
    # Имя поля для сообщений проверки
    field_name: str
    # Полный тег, по которому ожидается пересчет
    tag: str
    # Ожидаемое значение пересчета (None при ожидаемой невалидности)
    expected_value: Optional[float]
    # Ожидание теста: пересчет должен стать невалидным
    expected_invalid: bool
    # Формула пересчета с подставленными значениями - для отчета
    calc_text: str


@dataclass(frozen=True)
class RecalcStep:
    """Ожидания пересчетов после одной записи теста."""

    # Запись теста, после которой ожидаются пересчеты
    action: WriteTag
    # Ожидания пересчетов по тегам-результатам
    checks: Tuple[RecalcCheck, ...]


@dataclass(frozen=True)
class WriteConfirmation:
    """Подтверждение записи тестом одного значения: ответ hmi-backend и WS-эхо тега."""

    # Значение ответа CALL_ANSWER на tag_set: True при успешной записи
    response: Any
    # Текст ошибки запроса tag_set, если ответ не получен
    response_error: Optional[str]
    # Первое новое значение тега после границы ожидания; None при таймауте эха
    echo_record: Optional[TagValue]


@dataclass
class HeadInputs:
    """Входы формулы напора на момент после очередной записи теста."""

    press: Optional[float]
    ro: Optional[float]
    height_correction: Optional[float]
    manual: bool


@dataclass
class DeltaInputs:
    """Входы расчета плановых отклонений на момент после очередной записи теста."""

    press_deltas: Dict[str, Optional[float]]
    ro_schedule: Optional[float]
    ro: Optional[float]


@dataclass(frozen=True)
class HeadDeltaScheduleCase(KipObject, BaseCaseConfig):
    """Проверка расчета одного планового отклонения напора: запись входа и сверка с формулой."""

    # Текст шага проверки в отчете: какое отклонение пересчитывается и из чего
    check_step: str = ""
    # Путь атрибута планового отклонения давления (вход расчета)
    press_attr: str = ""
    # Путь атрибута планового отклонения напора (результат расчета)
    head_attr: str = ""
    # Отклонение давления, записываемое действием теста
    press_delta: Optional[float] = None

    def __post_init__(self) -> None:
        """Проверяет, что задана проверяемая пара входа и результата расчета."""
        super().__post_init__()
        if not self.check_step or not self.press_attr or not self.head_attr:
            raise ValueError("HeadDeltaScheduleCase: check_step, press_attr и head_attr обязательны")
