"""Модели проверок расчета напора на объектах типа KIP."""

from __future__ import annotations

from dataclasses import dataclass

from configs.base import BaseCaseConfig
from models.tnsvhydro_kip_objects import KipObject


@dataclass(frozen=True)
class HeadCalcCase(KipObject, BaseCaseConfig):
    """Проверка расчета напора: записываем давление и сверяем напор с формулой."""


@dataclass(frozen=True)
class HeadDeltaScheduleCase(KipObject, BaseCaseConfig):
    """Проверка расчета плановых отклонений напора: записываем отклонения давления и сверяем с формулой."""
