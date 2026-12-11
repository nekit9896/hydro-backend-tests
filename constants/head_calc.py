"""Константы расчета напора."""

from typing import Dict, Tuple

# Коэффициент пересчета давления (МПа) в столб жидкости (м): 1e6 / (ro * g)
HEAD_COEFF = 101970.0

# Минимальная плотность (кг/м3): при меньшем или отсутствующем значении берется она.
MIN_DENSITY = 500.0

# Допуск сравнения расчетного и фактического напора (м): округления float в сервисе.
ABS_TOLERANCE_M = 0.5

# Допуск сверки записанного и подтверждённого давления (МПа): точность хранения float.
PRESS_CONFIRM_TOLERANCE_MPA = 1e-6

# Пути атрибутов объекта (относительно тега объекта)
ATTR_PRESS = ".TI.Press"
ATTR_RO = ".TI.Ro"
ATTR_HEIGHT = ".Height"
ATTR_HEAD = ".TI.Head"
ATTR_RO_SCHEDULE = ".TI.RoSchedule"
ATTR_PRESS_DELTA_SCHEDULE_MAX = ".TI.PressDeltaScheduleMax"
ATTR_PRESS_DELTA_SCHEDULE_MIN = ".TI.PressDeltaScheduleMin"
ATTR_PRESS_DELTA_SCHEDULE_RANGE_MAX = ".TI.PressDeltaScheduleRangeMax"
ATTR_PRESS_DELTA_SCHEDULE_RANGE_MIN = ".TI.PressDeltaScheduleRangeMin"
ATTR_HEAD_DELTA_SCHEDULE_MAX = ".TI.HeadDeltaScheduleMax"
ATTR_HEAD_DELTA_SCHEDULE_MIN = ".TI.HeadDeltaScheduleMin"
ATTR_HEAD_DELTA_SCHEDULE_RANGE_MAX = ".TI.HeadDeltaScheduleRangeMax"
ATTR_HEAD_DELTA_SCHEDULE_RANGE_MIN = ".TI.HeadDeltaScheduleRangeMin"
ATTR_MANUAL = ".State.Manual"
ATTR_HEIGHT_CORRECTION = ".HeightCorrection"

# Пути атрибутов плановых отклонений: запись каждого пересчитывает все четыре (KipHeadAlg.calcHeadDeltaRangeSchedule)
DELTA_SCHEDULE_PRESS_ATTRS: Tuple[str, ...] = (
    ATTR_PRESS_DELTA_SCHEDULE_MAX,
    ATTR_PRESS_DELTA_SCHEDULE_MIN,
    ATTR_PRESS_DELTA_SCHEDULE_RANGE_MAX,
    ATTR_PRESS_DELTA_SCHEDULE_RANGE_MIN,
)
DELTA_SCHEDULE_HEAD_ATTRS: Tuple[str, ...] = (
    ATTR_HEAD_DELTA_SCHEDULE_MAX,
    ATTR_HEAD_DELTA_SCHEDULE_MIN,
    ATTR_HEAD_DELTA_SCHEDULE_RANGE_MAX,
    ATTR_HEAD_DELTA_SCHEDULE_RANGE_MIN,
)

# Названия атрибутов для текстов шагов отчета
ATTR_TITLES: Dict[str, str] = {
    ATTR_PRESS: "давления",
    ATTR_RO: "плотности",
    ATTR_HEIGHT: "высотной отметки",
    ATTR_MANUAL: "ручного режима",
    ATTR_HEIGHT_CORRECTION: "ручной высотной отметки",
    ATTR_RO_SCHEDULE: "плановой плотности",
    ATTR_PRESS_DELTA_SCHEDULE_MAX: "верхнего планового отклонения давления",
    ATTR_PRESS_DELTA_SCHEDULE_MIN: "нижнего планового отклонения давления",
    ATTR_PRESS_DELTA_SCHEDULE_RANGE_MAX: "максимального планового отклонения давления",
    ATTR_PRESS_DELTA_SCHEDULE_RANGE_MIN: "минимального планового отклонения давления",
}
