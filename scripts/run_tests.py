"""Точка входа CI-джобы тестов: pytest, публикация в TestOps и ссылка на прогон.

Аргументы командной строки передаются в pytest без изменений. После pytest
результаты Allure упаковываются и отправляются в TestOps, а последней строкой
лога печатается ссылка на прогон.
"""

from __future__ import annotations

import os
import subprocess
import sys
from typing import Optional, Sequence

from sdku_test_tools.testops import (
    TestOpsConfig,
    TestOpsPublishResult,
    build_reports_url,
    publish_allure_results,
)
from sdku_test_tools.utils.errors import ConfigError

from constants import stand as stand_const
from constants import testops as testops_const


def main(argv: Optional[Sequence[str]] = None) -> int:
    """Запускает pytest, публикует результаты в TestOps и печатает ссылку.

    Возвращает код возврата pytest. Ошибка публикации статус не меняет;
    ошибка конфигурации стенда - отдельный код возврата без запуска pytest.
    Ссылка на TestOps печатается последней строкой в любом случае.
    """
    if argv is None:
        pytest_args = list(sys.argv[1:])
    else:
        pytest_args = list(argv)
    final_url = _fallback_reports_url()
    try:
        stand = _prepare_stand()
        config = _build_testops_config(stand)
        pytest_code = _run_pytest(pytest_args)
        publish_result = publish_allure_results(config)
        if publish_result.url:
            final_url = publish_result.url
        _print_publish_result(publish_result)
        return pytest_code
    except ConfigError as error:
        print(f"Запуск тестов невозможен: {error}")
        return testops_const.STAND_ERROR_EXIT_CODE
    except Exception as error:  # noqa: BLE001 - ссылка на TestOps печатается в любом случае
        print(f"Непредвиденная ошибка запуска тестов: {type(error).__name__}: {error}")
        return testops_const.UNEXPECTED_ERROR_EXIT_CODE
    finally:
        print(f"TestOps: {final_url}")


def _prepare_stand() -> str:
    """Читает и проверяет STAND, подставляет URL сервисов в окружение."""
    stand = stand_const.get_stand()
    stand_const.apply_stand_env()
    return stand


def _build_testops_config(stand: str) -> TestOpsConfig:
    """Собирает параметры публикации результатов текущего прогона в TestOps."""
    return TestOpsConfig(
        host=testops_const.get_testops_host(),
        stand=stand,
        description=_read_description(),
        scheme=testops_const.TESTOPS_SCHEME,
        upload_endpoint=testops_const.TESTOPS_UPLOAD_ENDPOINT,
        reports_endpoint=testops_const.TESTOPS_REPORTS_ENDPOINT,
        timeout_s=testops_const.TESTOPS_UPLOAD_TIMEOUT_S,
        results_dir=testops_const.RESULTS_DIR,
        archive_path=testops_const.ARCHIVE_PATH,
    )


def _fallback_reports_url() -> str:
    """Ссылка на список прогонов TestOps: страховка для последней строки лога."""
    raw_stand = os.environ.get(stand_const.STAND_ENV, "").strip()
    try:
        return build_reports_url(_build_testops_config(raw_stand))
    except Exception as error:  # noqa: BLE001 - ссылка должна быть напечатана в любом случае
        print(f"Не удалось построить ссылку TestOps: {type(error).__name__}: {error}")
        host = testops_const.get_testops_host()
        return f"{testops_const.TESTOPS_SCHEME}://{host}{testops_const.TESTOPS_REPORTS_ENDPOINT}"


def _read_description() -> Optional[str]:
    """Описание прогона из DESCRIPTION без краевых пробелов; пусто - None."""
    raw = os.environ.get(testops_const.DESCRIPTION_ENV, "").strip()
    return raw or None


def _run_pytest(pytest_args: Sequence[str]) -> int:
    """Запускает pytest в корне репозитория с переданными аргументами."""
    command = [sys.executable, "-m", "pytest", *pytest_args]
    completed = subprocess.run(command, cwd=testops_const.REPO_ROOT, check=False)
    return completed.returncode


def _print_publish_result(result: TestOpsPublishResult) -> None:
    """Печатает итог публикации до финальной ссылки: run_id или ошибку."""
    if result.success:
        print(f"Публикация результатов в TestOps выполнена: run_id={result.run_id}")
        return
    print(f"Публикация результатов в TestOps не выполнена: {result.error}")


if __name__ == "__main__":
    sys.exit(main())
