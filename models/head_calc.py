"""Модели проверок расчета напора на объектах типа KIP."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional, Tuple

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
    # Текст шага проверки наличия состояния - только для ожидаемой невалидности пересчета
    state_check_step: Optional[str]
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
class HeadDeltaScheduleCase(KipObject, BaseCaseConfig):
    """Проверка расчета плановых отклонений напора: записываем отклонения давления и сверяем с формулой."""
