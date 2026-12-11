"""Конфиги проверок расчета напора для точек измерения давления."""

from __future__ import annotations

from typing import Tuple

from configs.base import BaseCaseConfig, WriteTag
from constants.head_calc import (
    ATTR_HEAD_DELTA_SCHEDULE_MAX,
    ATTR_HEAD_DELTA_SCHEDULE_MIN,
    ATTR_HEAD_DELTA_SCHEDULE_RANGE_MAX,
    ATTR_HEAD_DELTA_SCHEDULE_RANGE_MIN,
    ATTR_HEIGHT_CORRECTION,
    ATTR_MANUAL,
    ATTR_PRESS,
    ATTR_PRESS_DELTA_SCHEDULE_MAX,
    ATTR_PRESS_DELTA_SCHEDULE_MIN,
    ATTR_PRESS_DELTA_SCHEDULE_RANGE_MAX,
    ATTR_PRESS_DELTA_SCHEDULE_RANGE_MIN,
    ATTR_RO,
    ATTR_RO_SCHEDULE,
)
from models.head_calc import HeadCalcCase, HeadDeltaScheduleCase

# Тег точки измерения давления, на которой проверяется расчет напора.
KIP_TAG = "TNSVHYDRO:PRNK_LU_555_ZDV_75-Pin"

ALGORITHM = "KipHeadAlg"

HEAD_CALC_CONFIG = HeadCalcCase(
    config_name="head_calc",
    case_conflu=("HY-CALC-001",),
    algorithm=ALGORITHM,
    title=f"{KIP_TAG}: Расчет напора от давления",
    description="Проверка формулы расчета напора: при записи давления напор должен пересчитаться как "
                "Head = (Press / Ro) * 101970 + Height от текущих значений плотности и высотной отметки стенда.",
    kip_tag=KIP_TAG,
    object_tag=KIP_TAG,
    press=8.0,
    actions=(WriteTag(tag=KIP_TAG + ATTR_PRESS, value=8.0),),
)

HEAD_MANUAL_CONFIG = HeadCalcCase(
    config_name="head_manual",
    case_conflu=("HY-CALC-002",),
    algorithm=ALGORITHM,
    title=f"{KIP_TAG}: Расчет напора при ручной корректировке высоты",
    description="Проверка формулы расчета напора в ручном режиме: "
                "при включенной ручной корректировке высоты напор должен считаться от ручной высотной отметки "
                "Head = (Press / Ro) * 101970 + HeightCorrection.",
    kip_tag=KIP_TAG,
    object_tag=KIP_TAG,
    manual=True,
    height_correction=130.0,
    press=8.0,
    actions=(
        WriteTag(tag=KIP_TAG + ATTR_MANUAL, value=True),
        WriteTag(tag=KIP_TAG + ATTR_HEIGHT_CORRECTION, value=130.0),
        WriteTag(tag=KIP_TAG + ATTR_PRESS, value=8.0),
    ),
)

HEAD_MIN_DENSITY_CONFIG = HeadCalcCase(
    config_name="head_min_density",
    case_conflu=("HY-CALC-003",),
    algorithm=ALGORITHM,
    title=f"{KIP_TAG}: Расчет напора при плотности ниже минимальной",
    description="Проверка формулы расчета напора при низкой плотности: "
                "при плотности ниже минимальной (500 кг/м3) расчет должен вестись по минимальной плотности.",
    kip_tag=KIP_TAG,
    object_tag=KIP_TAG,
    ro=499.0,
    press=8.0,
    actions=(
        WriteTag(tag=KIP_TAG + ATTR_RO, value=499.0),
        WriteTag(tag=KIP_TAG + ATTR_PRESS, value=8.0),
    ),
)

HEAD_RO_MISSING_CONFIG = HeadCalcCase(
    config_name="head_ro_missing",
    case_conflu=("HY-CALC-003",),
    algorithm=ALGORITHM,
    title=f"{KIP_TAG}: Расчет напора без данных о плотности",
    description="Проверка формулы расчета напора без данных о плотности: если плотность отсутствует, "
                "расчет должен вестись по минимальной плотности (500 кг/м3).",
    kip_tag=KIP_TAG,
    object_tag=KIP_TAG,
    ro=0.0,
    press=8.0,
    actions=(
        WriteTag(tag=KIP_TAG + ATTR_RO, value=0.0, invalid=True),
        WriteTag(tag=KIP_TAG + ATTR_PRESS, value=8.0),
    ),
)

HEAD_INVALID_PRESS_CONFIG = HeadCalcCase(
    config_name="head_invalid_press",
    case_conflu=("HY-CALC-004",),
    algorithm=ALGORITHM,
    title=f"{KIP_TAG}: Расчет напора при невалидном давлении",
    description="Проверка расчета напора при невалидном давлении: "
                "если давление помечено невалидным, расчетный напор тоже должен стать невалидным",
    kip_tag=KIP_TAG,
    object_tag=KIP_TAG,
    press=8.0,
    actions=(WriteTag(tag=KIP_TAG + ATTR_PRESS, value=8.0, invalid=True),),
)

HEAD_DELTA_SCHEDULE_CONFIG = HeadDeltaScheduleCase(
    config_name="head_delta_schedule",
    case_conflu=("HY-CALC-080",),
    algorithm=ALGORITHM,
    title=f"{KIP_TAG}: Расчет плановых отклонений напора",
    description="Проверка формулы расчета плановых отклонений напора: "
                "при записи отклонений давления отклонения напора должны пересчитаться как "
                "HeadDelta = (PressDelta / Ro) * 101970 от текущей плотности.",
    kip_tag=KIP_TAG,
    object_tag=KIP_TAG,
    press_delta_schedule_max=0.2,
    press_delta_schedule_min=-0.1,
    press_delta_schedule_range_max=0.3,
    press_delta_schedule_range_min=-0.2,
    actions=(
        WriteTag(tag=KIP_TAG + ATTR_PRESS_DELTA_SCHEDULE_MAX, value=0.2),
        WriteTag(tag=KIP_TAG + ATTR_PRESS_DELTA_SCHEDULE_MIN, value=-0.1),
        WriteTag(tag=KIP_TAG + ATTR_PRESS_DELTA_SCHEDULE_RANGE_MAX, value=0.3),
        WriteTag(tag=KIP_TAG + ATTR_PRESS_DELTA_SCHEDULE_RANGE_MIN, value=-0.2),
    ),
)

HEAD_DELTA_SCHEDULE_ROSCHEDULE_CONFIG = HeadDeltaScheduleCase(
    config_name="head_delta_schedule_roschedule",
    case_conflu=("HY-CALC-080",),
    algorithm=ALGORITHM,
    title=f"{KIP_TAG}: Расчет плановых отклонений напора с плановой плотностью",
    description="Проверка формулы расчета плановых отклонений напора с плановой плотностью: "
                "если задана плановая плотность, расчет отклонений напора должен вестись по ней, а не по фактической.",
    kip_tag=KIP_TAG,
    object_tag=KIP_TAG,
    ro_schedule=800.0,
    press_delta_schedule_max=0.2,
    press_delta_schedule_min=-0.1,
    press_delta_schedule_range_max=0.3,
    press_delta_schedule_range_min=-0.2,
    actions=(
        WriteTag(tag=KIP_TAG + ATTR_PRESS_DELTA_SCHEDULE_MAX, value=0.2),
        WriteTag(tag=KIP_TAG + ATTR_PRESS_DELTA_SCHEDULE_MIN, value=-0.1),
        WriteTag(tag=KIP_TAG + ATTR_PRESS_DELTA_SCHEDULE_RANGE_MAX, value=0.3),
        WriteTag(tag=KIP_TAG + ATTR_PRESS_DELTA_SCHEDULE_RANGE_MIN, value=-0.2),
        WriteTag(tag=KIP_TAG + ATTR_RO_SCHEDULE, value=800.0),
    ),
)

HEAD_CALC_CONFIGS: Tuple[BaseCaseConfig, ...] = (
    HEAD_CALC_CONFIG,
    HEAD_MANUAL_CONFIG,
    HEAD_MIN_DENSITY_CONFIG,
    HEAD_RO_MISSING_CONFIG,
    HEAD_INVALID_PRESS_CONFIG,
    HEAD_DELTA_SCHEDULE_CONFIG,
    HEAD_DELTA_SCHEDULE_ROSCHEDULE_CONFIG,
)
