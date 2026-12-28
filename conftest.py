"""Корневой conftest каркаса автотестов гидроуклона.

Собирает обвязки sdku_test_tools.fixtures и обеспечивает механику каркаса:
автоподхват конфигов тестов, авто-маркировку уровней, группировку Allure,
фильтр по кейсам каталога (--case).
"""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Set

import allure
import pytest
from sdku_test_tools.fixtures.allure_fixtures import apply_hierarchy
from sdku_test_tools.fixtures.config_registry import discover_configs, parametrize_by_annotation
from sdku_test_tools.fixtures.env_fixtures import make_env_fixture
from sdku_test_tools.fixtures.slots import cleanup_slot, health_check_slot

from clients import stand_config as stand_config_client
from constants import stand as stand_const
from constants import stand_config as stand_config_const
from utils.helpers import stand_config_helpers as stand_config_helpers

# Пакет конфигов тестов; сканируется рекурсивно при старте сессии.
CONFIGS_PACKAGE = "configs"
# Уровневый маркер по директории теста (единственное место для расширения).
_LEVEL_MARKER_BY_DIR: Dict[str, str] = {
    "integr_hydro_calc_tests": "integration",
    "integr_hydro_mod_hist_tests": "integration",
    "system_tests": "system",
}
# Allure parent_suite (вид тестов) по директории теста."""
_PARENT_SUITE_BY_DIR: Dict[str, str] = {
    "integr_hydro_calc_tests": "hydro-calc",
    "integr_hydro_mod_hist_tests": "hydro-mod-hist",
    "system_tests": "system",
}
# Фикстура загрузки .env при старте сессии (переменные gitlab ci приоритетнее)."""
env = make_env_fixture()


@pytest.fixture(scope="session", autouse=True)
def apply_default_tag_values(env: bool) -> None:
    """Заполняет теги конфигурации стенда значениями по умолчанию до первого теста сессии.

    Скачивает из TestOps вложение с файлом дефолтных значений тегов <проект>_tag_values.json,
    проверяет наличие проекта TNSVHYDRO в data-manager и загружает полученные
    записи в cspa-impexp. Выполняется один раз за сессию для всех тестов гидроуклона;
    ошибка получения или загрузки конфигурации прерывает прогон.
    """
    stand_const.apply_stand_env()
    project_name = stand_config_const.PROJECT_NAME
    expected_filename = stand_config_helpers.default_tag_values_filename(project_name)
    client = stand_config_client.build_stand_config_client()
    with allure.step("Подготовка конфигурации стенда значениями тегов по умолчанию"):
        with allure.step(f"Скачивание файла дефолтных значений {expected_filename} из TestOps"):
            attachment_id, records = client.download_default_records(project_name)
        with allure.step(f"Проверка наличия проекта {project_name} в data-manager"):
            project_id = client.find_project_id(project_name)
        with allure.step("Загрузка значений тегов по умолчанию в cspa-impexp"):
            messages = client.upload_default_records(records)
        summary = (
            f"Файл дефолтных значений: {expected_filename}; "
            f"Записей значений тегов: {len(records)}; id вложения: {attachment_id}; "
            f"id проекта {project_name}: {project_id}; сообщений сервиса: {len(messages)}"
        )
        allure.attach(summary, name="Сводка загрузки конфигурации стенда", attachment_type=allure.attachment_type.TEXT)


@pytest.fixture(autouse=True)
def health_check() -> bool:
    """Точка расширения проверки готовности стенда"""
    return health_check_slot()


@pytest.fixture(autouse=True)
def cleanup() -> None:
    """Точка расширения очистки состояния прогонов"""
    cleanup_slot()


@pytest.fixture(autouse=True)
def allure_hierarchy(request: pytest.FixtureRequest) -> None:
    """Группирует прогон в Allure: вид тестов → алгоритм → кейс → имя конфига."""
    parent_suite = _parent_suite_of(request.node)
    if parent_suite is None:
        return
    config = _param_config(request)
    if config is None:
        apply_hierarchy(request.node, parent_suite=parent_suite, suite=_algorithm_of(request.node))
        return
    apply_hierarchy(
        request.node,
        parent_suite=parent_suite,
        suite=_algorithm_label(config),
        story=", ".join(config.case_conflu),
        parameter=config.config_name,
    )


def pytest_addoption(parser: pytest.Parser) -> None:
    """Регистрирует опцию --case: запуск всех тестов указанных кейсов каталога."""
    parser.addoption(
        "--case",
        action="store",
        default=None,
        help="Запустить тесты кейсов каталога через запятую. Пример: --case=HY-CALC-014,HY-CALC-021",
    )


def pytest_configure(config: pytest.Config) -> None:
    """Сканирует пакет конфигов до сборки тестов (автоподхват конфигов)."""
    stand_const.apply_stand_env()
    discover_configs(CONFIGS_PACKAGE)


def pytest_generate_tests(metafunc: pytest.Metafunc) -> None:
    """Привязывает к тесту конфиги тестов по аннотации типа аргумента."""
    parametrize_by_annotation(metafunc)


def pytest_collection_modifyitems(config: pytest.Config, items: List[pytest.Item]) -> None:
    """Назначает уровневые маркеры по директории и применяет фильтр --case."""
    for item in items:
        _add_level_marker(item)
    case_ids = _parse_case_option(config.getoption("--case"))
    if not case_ids:
        return
    kept = _filter_items_by_case(items, case_ids)
    removed = [item for item in items if item not in kept]
    config.hook.pytest_deselected(items=removed)
    items[:] = kept


def _add_level_marker(item: pytest.Item) -> None:
    """Добавляет маркер уровня (integration/system) по директории теста."""
    for part in Path(str(item.path)).parts:
        level = _LEVEL_MARKER_BY_DIR.get(part)
        if level and not item.get_closest_marker(level):
            item.add_marker(getattr(pytest.mark, level))
            return


def _parse_case_option(raw: Optional[str]) -> Set[str]:
    """Разбирает --case в множество ID кейсов (пусто - фильтр выключен)."""
    return {case_id.strip() for case_id in (raw or "").split(",") if case_id.strip()}


def _filter_items_by_case(items: List[pytest.Item], case_ids: Set[str]) -> List[pytest.Item]:
    """Оставляет тесты, чьи маркеры case_conflu пересекаются с case_ids."""
    kept: List[pytest.Item] = []
    for item in items:
        marked = {case_id for marker in item.iter_markers("case_conflu") for case_id in marker.args}
        if marked.intersection(case_ids):
            kept.append(item)
    return kept


def _parent_suite_of(node: pytest.Item) -> Optional[str]:
    """Возвращает Allure parent_suite (вид тестов) по директории теста."""
    for part in Path(str(node.path)).parts:
        parent_suite = _PARENT_SUITE_BY_DIR.get(part)
        if parent_suite:
            return parent_suite
    return None


def _algorithm_of(node: pytest.Item) -> str:
    """Имя алгоритма для теста без конфига: имя файла теста без префикса test_."""
    stem = Path(str(node.path)).stem
    return stem.removeprefix("test_")


def _algorithm_label(config: Any) -> str:
    """Имя тестируемого алгоритма для отчёта"""
    module = sys.modules.get(type(config).__module__)
    title = getattr(module, "ALGORITHM_TITLE", "")
    name = getattr(module, "ALGORITHM_NAME", "")
    if title and name:
        return f"{title} ({name})"
    return title or name or type(config).__module__.rsplit(".", 1)[-1]


def _param_config(request: pytest.FixtureRequest) -> Optional[Any]:
    """Возвращает конфиг теста из параметризации теста."""
    callspec = getattr(request.node, "callspec", None)
    if callspec is None:
        return None
    return callspec.params.get("config")
