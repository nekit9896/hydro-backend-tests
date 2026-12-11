"""Зеркала объектов конфигурации data-manager по типам."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional


@dataclass(frozen=True)
class KipObject:
    """
    Объект типа KIP (датчик давления) из конфигурации data-manager.

    Поля повторяют атрибуты типа KIP. Тест заполняет только те поля, которые участвуют в проверке.
    """

    # Полный тег объекта, например TNSVHYDRO:PRNK_LU_555_ZDV_75-Pin
    object_tag: str = ""

    # --- Общие атрибуты ---
    # .Name - Наименование датчика
    name: Optional[str] = None
    # .Km - Километровая отметка датчика
    km: Optional[float] = None
    # .Height - Высотная отметка датчика
    height: Optional[float] = None
    # .HeightCorrection - Высотная отметка, введенная вручную
    height_correction: Optional[float] = None
    # .ARMTid - id в АРМ технолога
    armt_id: Optional[str] = None

    # --- State: Состояние ---
    # .State.Disable - Флаг ручного отключения датчика
    disable: Optional[bool] = None
    # .State.Manual - Отключение/включение пользовательской корректировки высоты
    manual: Optional[bool] = None
    # .State.Station - Признак стационарности для датчика
    station: Optional[bool] = None
    # .State.Visible - Видимость датчика (по сегменту)
    visible: Optional[bool] = None
    # .State.DisableVTOR - Флаг отключения датчика по ВТОР
    disable_vtor: Optional[bool] = None
    # .State.RemontStatus - Статус вывода в ремонт
    remont_status: Optional[int] = None

    # --- Alm: Аварийные сигналы ---
    # .Alm.AlmDevRangeMax - Выход показаний датчика за максимальную границу коридора
    alm_dev_range_max: Optional[bool] = None
    # .Alm.AlmDevRangeMin - Выход показаний датчика за минимальную границу коридора
    alm_dev_range_min: Optional[bool] = None
    # .Alm.AlmDevRange - Выход показаний датчика за границы коридора
    alm_dev_range: Optional[bool] = None
    # .Alm.AlmLimitHiCSPA - Превышена предельная уставка ЦСПА
    alm_limit_hi_cspa: Optional[bool] = None
    # .Alm.AlmFailOff - Выключение датчика по достоверности значения давления
    alm_fail_off: Optional[bool] = None
    # .Alm.AlmMinElevation - Напор ниже профиля
    alm_min_elevation: Optional[bool] = None
    # .Alm.AlmMaxElevation - Напор выше профиля
    alm_max_elevation: Optional[bool] = None

    # --- TI: Телеизмерение ---
    # .TI.Press - Текущее давление
    press: Optional[float] = None
    # .TI.Ro - Плотность, рассчитанная в точке расположения датчика
    ro: Optional[float] = None
    # .TI.Head - Текущий напор
    head: Optional[float] = None
    # .TI.HeadDelta - Отклонение напора
    head_delta: Optional[float] = None
    # .TI.PressDelta - Отклонение давления
    press_delta: Optional[float] = None
    # .TI.HeadStation - Зарегистрированный напор
    head_station: Optional[float] = None
    # .TI.PressStation - Зарегистрированное давление
    press_station: Optional[float] = None
    # .TI.PressRangeMax - Максимальная граница коридоров давлений
    press_range_max: Optional[float] = None
    # .TI.PressRangeMin - Минимальная граница коридоров давлений
    press_range_min: Optional[float] = None
    # .TI.HeadRangeMax - Максимальная граница коридоров напоров
    head_range_max: Optional[float] = None
    # .TI.HeadRangeMin - Минимальная граница коридоров напоров
    head_range_min: Optional[float] = None
    # .TI.RoSchedule - Плановая плотность
    ro_schedule: Optional[float] = None
    # .TI.PressDeltaScheduleMax - Верхняя граница отклонения давления от планового значения
    press_delta_schedule_max: Optional[float] = None
    # .TI.PressDeltaScheduleMin - Нижняя граница отклонения давления от планового значения
    press_delta_schedule_min: Optional[float] = None
    # .TI.PressDeltaScheduleRangeMax - Плановая верхняя граница допустимого отклонения давления
    press_delta_schedule_range_max: Optional[float] = None
    # .TI.PressDeltaScheduleRangeMin - Плановая нижняя граница допустимого отклонения давления
    press_delta_schedule_range_min: Optional[float] = None
    # .TI.HeadDeltaScheduleMax - Плановая верхняя граница допустимого отклонения напора
    head_delta_schedule_max: Optional[float] = None
    # .TI.HeadDeltaScheduleMin - Плановая нижняя граница допустимого отклонения напора
    head_delta_schedule_min: Optional[float] = None
    # .TI.HeadDeltaScheduleRangeMax - Плановая верхняя граница допустимого отклонения напора
    head_delta_schedule_range_max: Optional[float] = None
    # .TI.HeadDeltaScheduleRangeMin - Плановая нижняя граница допустимого отклонения напора
    head_delta_schedule_range_min: Optional[float] = None
