"""Модели проверок расчета напора на объектах типа KIP."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

from configs.base import BaseCaseConfig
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
class HeadDeltaScheduleCase(KipObject, BaseCaseConfig):
    """Проверка расчета плановых отклонений напора: записываем отклонения давления и сверяем с формулой."""
