"""Конфиги проверок расчета напора для точек измерения давления."""

from __future__ import annotations

from typing import Tuple

from configs.base import BaseCaseConfig, WriteTag
from constants import head_calc as head_calc_const
from models.head_calc import HeadCalcCase, HeadDeltaScheduleCase

# Тег точки измерения давления, на которой проверяется расчет напора.
KIP_TAG = "TNSVHYDRO:PRNK_LU_555_ZDV_75-Pin"

ALGORITHM = "KipHeadAlg"

HEAD_CALC_CONFIG = HeadCalcCase(
    config_name="head_calc",
    case_conflu=("HY-CALC-001",),
    algorithm=ALGORITHM,
    title="Расчет напора от давления",
    description="Проверка формулы расчета напора: при записи давления напор должен пересчитаться как "
    "Head = (Press / Ro) * 101970 + Height от текущих значений плотности и высотной отметки стенда.",
    object_tag=KIP_TAG,
    press=8.0,
    actions=(WriteTag(tag=KIP_TAG + head_calc_const.ATTR_PRESS, value=8.0),),
)

HEAD_MANUAL_CONFIG = HeadCalcCase(
    config_name="head_manual",
    case_conflu=("HY-CALC-002",),
    algorithm=ALGORITHM,
    title="Расчет напора при ручной корректировке высоты",
    description="Проверка формулы расчета напора в ручном режиме: "
    "при включенной ручной корректировке высоты напор должен считаться от ручной высотной отметки "
    "Head = (Press / Ro) * 101970 + HeightCorrection.",
    object_tag=KIP_TAG,
    manual=True,
    height_correction=130.0,
    press=8.0,
    actions=(
        WriteTag(tag=KIP_TAG + head_calc_const.ATTR_MANUAL, value=True),
        WriteTag(tag=KIP_TAG + head_calc_const.ATTR_HEIGHT_CORRECTION, value=130.0),
        WriteTag(tag=KIP_TAG + head_calc_const.ATTR_PRESS, value=8.0),
    ),
)

HEAD_MIN_DENSITY_CONFIG = HeadCalcCase(
    config_name="head_min_density",
    case_conflu=("HY-CALC-003",),
    algorithm=ALGORITHM,
    title="Расчет напора при плотности ниже минимальной",
    description="Проверка формулы расчета напора при низкой плотности: "
    "при плотности ниже минимальной (500 кг/м3) расчет должен вестись по минимальной плотности.",
    object_tag=KIP_TAG,
    ro=499.0,
    press=8.0,
    actions=(
        WriteTag(tag=KIP_TAG + head_calc_const.ATTR_RO, value=499.0),
        WriteTag(tag=KIP_TAG + head_calc_const.ATTR_PRESS, value=8.0),
    ),
)

HEAD_RO_MISSING_CONFIG = HeadCalcCase(
    config_name="head_ro_missing",
    case_conflu=("HY-CALC-003",),
    algorithm=ALGORITHM,
    title="Расчет напора без данных о плотности",
    description="Проверка формулы расчета напора без данных о плотности: если плотность отсутствует, "
    "расчет должен вестись по минимальной плотности (500 кг/м3).",
    object_tag=KIP_TAG,
    ro=0.0,
    press=8.0,
    actions=(
        WriteTag(tag=KIP_TAG + head_calc_const.ATTR_RO, value=0.0, invalid=True),
        WriteTag(tag=KIP_TAG + head_calc_const.ATTR_PRESS, value=8.0),
    ),
)

HEAD_INVALID_PRESS_CONFIG = HeadCalcCase(
    config_name="head_invalid_press",
    case_conflu=("HY-CALC-004",),
    algorithm=ALGORITHM,
    title="Расчет напора при невалидном давлении",
    description="Проверка расчета напора при невалидном давлении: "
    "если давление помечено невалидным, расчетный напор тоже должен стать невалидным",
    additional_info=(
        "Дополнительная информация: ТЗ не описывает невалидное или отсутствующее давление; код в этом случае "
        "записывает Head невалидным (NaN, invalid = true)."
    ),
    object_tag=KIP_TAG,
    press=8.0,
    expected_head_invalid=True,
    actions=(WriteTag(tag=KIP_TAG + head_calc_const.ATTR_PRESS, value=8.0, invalid=True),),
)

HEAD_DELTA_SCHEDULE_MAX_CONFIG = HeadDeltaScheduleCase(
    config_name="head_delta_schedule_max",
    case_conflu=("HY-CALC-080",),
    algorithm=ALGORITHM,
    title="Верхнее плановое отклонение напора от отклонения давления",
    description="Проверка формулы верхнего планового отклонения напора: запись верхнего планового отклонения "
    "давления 0.2 МПа; ожидаемый пересчет HeadDeltaScheduleMax = (0.2 / Ro) * 101970 от текущей плотности.",
    object_tag=KIP_TAG,
    check_step="Верхнее плановое отклонение напора пересчитывается из верхнего планового отклонения давления",
    press_attr=head_calc_const.ATTR_PRESS_DELTA_SCHEDULE_MAX,
    head_attr=head_calc_const.ATTR_HEAD_DELTA_SCHEDULE_MAX,
    press_delta=0.2,
    actions=(WriteTag(tag=KIP_TAG + head_calc_const.ATTR_PRESS_DELTA_SCHEDULE_MAX, value=0.2),),
)

HEAD_DELTA_SCHEDULE_MIN_CONFIG = HeadDeltaScheduleCase(
    config_name="head_delta_schedule_min",
    case_conflu=("HY-CALC-080",),
    algorithm=ALGORITHM,
    title="Нижнее плановое отклонение напора от отклонения давления",
    description="Проверка формулы нижнего планового отклонения напора: запись нижнего планового отклонения "
    "давления -0.1 МПа; ожидаемый пересчет HeadDeltaScheduleMin = (-0.1 / Ro) * 101970 от текущей плотности.",
    object_tag=KIP_TAG,
    check_step="Нижнее плановое отклонение напора пересчитывается из нижнего планового отклонения давления",
    press_attr=head_calc_const.ATTR_PRESS_DELTA_SCHEDULE_MIN,
    head_attr=head_calc_const.ATTR_HEAD_DELTA_SCHEDULE_MIN,
    press_delta=-0.1,
    actions=(WriteTag(tag=KIP_TAG + head_calc_const.ATTR_PRESS_DELTA_SCHEDULE_MIN, value=-0.1),),
)

HEAD_DELTA_SCHEDULE_RANGE_MAX_CONFIG = HeadDeltaScheduleCase(
    config_name="head_delta_schedule_range_max",
    case_conflu=("HY-CALC-080",),
    algorithm=ALGORITHM,
    title="Максимальное плановое отклонение напора от отклонения давления",
    description="Проверка формулы максимального планового отклонения напора (граница диапазона): запись "
    "максимального планового отклонения давления 0.3 МПа; ожидаемый пересчет "
    "HeadDeltaScheduleRangeMax = (0.3 / Ro) * 101970 от текущей плотности.",
    object_tag=KIP_TAG,
    check_step="Максимальное плановое отклонение напора пересчитывается из максимального планового отклонения давления",
    press_attr=head_calc_const.ATTR_PRESS_DELTA_SCHEDULE_RANGE_MAX,
    head_attr=head_calc_const.ATTR_HEAD_DELTA_SCHEDULE_RANGE_MAX,
    press_delta=0.3,
    actions=(WriteTag(tag=KIP_TAG + head_calc_const.ATTR_PRESS_DELTA_SCHEDULE_RANGE_MAX, value=0.3),),
)

HEAD_DELTA_SCHEDULE_RANGE_MIN_CONFIG = HeadDeltaScheduleCase(
    config_name="head_delta_schedule_range_min",
    case_conflu=("HY-CALC-080",),
    algorithm=ALGORITHM,
    title="Минимальное плановое отклонение напора от отклонения давления",
    description="Проверка формулы минимального планового отклонения напора (граница диапазона): запись "
    "минимального планового отклонения давления -0.2 МПа; ожидаемый пересчет "
    "HeadDeltaScheduleRangeMin = (-0.2 / Ro) * 101970 от текущей плотности.",
    object_tag=KIP_TAG,
    check_step="Минимальное плановое отклонение напора пересчитывается из минимального планового отклонения давления",
    press_attr=head_calc_const.ATTR_PRESS_DELTA_SCHEDULE_RANGE_MIN,
    head_attr=head_calc_const.ATTR_HEAD_DELTA_SCHEDULE_RANGE_MIN,
    press_delta=-0.2,
    actions=(WriteTag(tag=KIP_TAG + head_calc_const.ATTR_PRESS_DELTA_SCHEDULE_RANGE_MIN, value=-0.2),),
)

HEAD_DELTA_SCHEDULE_ROSCHEDULE_CONFIG = HeadDeltaScheduleCase(
    config_name="head_delta_schedule_roschedule",
    case_conflu=("HY-CALC-080",),
    algorithm=ALGORITHM,
    title="Плановое отклонение напора по плановой плотности",
    description="Проверка расчета планового отклонения напора по плановой плотности: запись верхнего планового "
    "отклонения давления 0.2 МПа и плановой плотности 800 кг/м3; промежуточный пересчет после записи отклонения "
    "идет по текущей плотности, итоговый после записи плановой плотности - по ней: "
    "HeadDeltaScheduleMax = (0.2 / 800) * 101970.",
    object_tag=KIP_TAG,
    check_step="Верхнее плановое отклонение напора пересчитывается по плановой плотности, а не по фактической",
    press_attr=head_calc_const.ATTR_PRESS_DELTA_SCHEDULE_MAX,
    head_attr=head_calc_const.ATTR_HEAD_DELTA_SCHEDULE_MAX,
    press_delta=0.2,
    ro_schedule=800.0,
    actions=(
        WriteTag(tag=KIP_TAG + head_calc_const.ATTR_PRESS_DELTA_SCHEDULE_MAX, value=0.2),
        WriteTag(tag=KIP_TAG + head_calc_const.ATTR_RO_SCHEDULE, value=800.0),
    ),
)

HEAD_CALC_CONFIGS: Tuple[BaseCaseConfig, ...] = (
    HEAD_CALC_CONFIG,
    HEAD_MANUAL_CONFIG,
    HEAD_MIN_DENSITY_CONFIG,
    HEAD_RO_MISSING_CONFIG,
    HEAD_INVALID_PRESS_CONFIG,
    HEAD_DELTA_SCHEDULE_MAX_CONFIG,
    HEAD_DELTA_SCHEDULE_MIN_CONFIG,
    HEAD_DELTA_SCHEDULE_RANGE_MAX_CONFIG,
    HEAD_DELTA_SCHEDULE_RANGE_MIN_CONFIG,
    HEAD_DELTA_SCHEDULE_ROSCHEDULE_CONFIG,
)
