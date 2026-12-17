"""Константы публикации результатов тестов в TestOps."""

from __future__ import annotations

import os
from pathlib import Path

# Переменные окружения для TestOps
TESTOPS_HOST_ENV = "TESTOPS_HOST"
TESTOPS_HOST = "testops.dev-03.scada.local"
TESTOPS_SCHEME = "https"
TESTOPS_UPLOAD_ENDPOINT = "/upload"
TESTOPS_REPORTS_ENDPOINT = "/reports/"
TESTOPS_UPLOAD_TIMEOUT_S = 20.0
ALLURE_RESULTS_DIR_NAME = "allure-results"
ALLURE_ARCHIVE_NAME = "allure-results.tar.gz"
DESCRIPTION_ENV = "DESCRIPTION"
REPO_ROOT = Path(__file__).resolve().parent.parent
RESULTS_DIR = REPO_ROOT / ALLURE_RESULTS_DIR_NAME
ARCHIVE_PATH = REPO_ROOT / ALLURE_ARCHIVE_NAME
# Код возврата при ошибке конфигурации стенда: pytest не запускался
STAND_ERROR_EXIT_CODE = 2
# Код возврата при непредвиденном сбое самого скрипта
UNEXPECTED_ERROR_EXIT_CODE = 1


def get_testops_host() -> str:
    """Возвращает хост TestOps: непустой TESTOPS_HOST из окружения, иначе константа."""
    raw = os.environ.get(TESTOPS_HOST_ENV, "").strip()
    return raw or TESTOPS_HOST
