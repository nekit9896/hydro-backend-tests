"""Темы системных тестов гидроуклона (вид: system).

Один модуль = одна тема: наследники
`BaseCaseConfig` и объекты `*_CONFIG`. Параллельные деревья:
`configs/system/<тема>.py` ↔ `scenarios/system/<тема>.py` ↔
`system_tests/test_<тема>.py`. ID кейсов - из каталога HY-SYS-*.
"""
