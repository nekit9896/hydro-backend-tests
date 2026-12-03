"""Темы интеграционных тестов hydro-calculation (вид: hydro-calc).

Один модуль = одна тема/алгоритм: наследники
`BaseCaseConfig` и объекты `*_CONFIG` (варианты проверок). Параллельные деревья:
`configs/integration/hydro_calc/<тема>.py` ↔ `scenarios/hydro_calc/<тема>.py` ↔
`integr_hydro_calc_tests/test_<тема>.py`. ID кейсов - из каталога HY-CALC-*.
"""
