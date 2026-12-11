"""Конфиги проверок расчета напора для точек измерения давления."""

from __future__ import annotations

from typing import Tuple

from models.head_calc import HeadCalcCase, HeadDeltaScheduleCase
from configs.base import BaseCaseConfig

# Тег точки измерения давления, на которой проверяется расчет напора.
KIP_TAG = "TNSVHYDRO:PRNK_LU_555_ZDV_75-Pin"

ALGORITHM = "KipHeadAlg"

HEAD_CALC_CONFIG = HeadCalcCase(
    config_name="head_calc",
    case_conflu=("HY-CALC-001",),
    algorithm=ALGORITHM,
    title=f"{ALGORITHM}: расчет напора от давления",
    description=(
        f"Проверка расчета напора для тега {KIP_TAG} в точке измерения сервиса hydro-calculation. "
        "Напор должен пересчитываться из давления по формуле "
        "Head = (Press / Ro) * 101970 + Height, где плотность и высотная отметка "
        "берутся из текущих значений стенда. Тест читает текущие плотность и высоту, "
        "записывает новое давление и проверяет, что напор пересчитался по формуле."
    ),
    kip_tag=KIP_TAG,
    press_value=8.0,
)

HEAD_DELTA_SCHEDULE_CONFIG = HeadDeltaScheduleCase(
    config_name="head_delta_schedule",
    case_conflu=("HY-CALC-080",),
    algorithm=ALGORITHM,
    title="KipHeadAlg: расчет плановых отклонений напора",
    description=(
        f"Проверка расчета плановых отклонений напора для тега {KIP_TAG} сервиса hydro-calculation. "
        "Отклонения напора должны пересчитываться из отклонений давления по формуле "
        "HeadDelta = (PressDelta / Ro) * 101970. Тест записывает отклонения давления "
        "и проверяет, что отклонения напора пересчитались по формуле от текущей плотности."
    ),
    kip_tag=KIP_TAG,
    d_press_max=0.2,
    d_press_min=-0.1,
    d_press_range_max=0.3,
    d_press_range_min=-0.2,
)

HEAD_CALC_CONFIGS: Tuple[BaseCaseConfig, ...] = (HEAD_CALC_CONFIG, HEAD_DELTA_SCHEDULE_CONFIG)
