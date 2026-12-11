"""Модели проверок расчета напора в точке измерения.

Модели описывают параметры проверки и ее оформление в отчете. Конкретные
проверки (объекты моделей) собираются в конфигах тестов.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional, Tuple

from configs.base import BaseCaseConfig


@dataclass(frozen=True)
class HeadCalcCase(BaseCaseConfig):
    """Проверка расчета напора: записываем давление и сверяем напор с формулой."""

    # Имя алгоритма сервиса hydro-calculation, который проверяется
    algorithm: str = ""

    # Название теста в отчете
    title: str = ""

    # Тег точки измерения давления
    kip_tag: str = ""

    # Давление (МПа), которое записывается в точку измерения для запуска расчета.
    press_value: float = 0.0


@dataclass(frozen=True)
class HeadDeltaScheduleCase(BaseCaseConfig):
    """Проверка расчета плановых отклонений напора: записываем отклонения давления и сверяем напор с формулой."""

    # Имя алгоритма сервиса hydro-calculation, который проверяется
    algorithm: str = ""

    # Название теста в отчете
    title: str = ""

    # Тег точки измерения давления
    kip_tag: str = ""

    # Верхняя граница планового отклонения давления (МПа).
    d_press_max: float = 0.0

    # Нижняя граница планового отклонения давления (МПа).
    d_press_min: float = 0.0

    # Максимальное плановое отклонение давления (МПа).
    d_press_range_max: float = 0.0

    # Минимальное плановое отклонение давления (МПа).
    d_press_range_min: float = 0.0
