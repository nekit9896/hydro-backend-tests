"""Константы подготовки стенда значениями тегов конфигурации по умолчанию."""

from __future__ import annotations

# ID тест-кейса TestOps с файлом дефолтных значений тегов проекта TNSVHYDRO
TESTOPS_CASE_ID_TNSVHYDRO_VALUES = 2
# Суффикс имени файла дефолтных значений; имя проекта добавляется в нижнем регистре
TAG_VALUES_FILENAME_SUFFIX = "_tag_values.json"
# Путь списка вложений тест-кейса и путь скачивания вложения
TESTOPS_ATTACHMENTS_PATH = "/test_cases/{case_id}/attachments"
TESTOPS_ATTACHMENT_PATH = "/test_cases/{case_id}/attachments/{attachment_id}"
# Параметр запроса и его значение для скачивания содержимого вложения
TESTOPS_ATTACHMENT_DOWNLOAD_PARAM = "download"
TESTOPS_ATTACHMENT_DOWNLOAD_VALUE = "1"
# Имя проекта, обязательного для тестов гидроуклона
PROJECT_NAME = "TNSVHYDRO"
# Путь списка проектов data-manager
DATA_MANAGER_PROJECTS_PATH = "/v1/configurator/project"
# Путь загрузки значений тегов в cspa-impexp
IMPEXP_TAG_VALUES_PATH = "/tag-value"
# Таймаут HTTP-запросов подготовки стенда, секунд
HTTP_TIMEOUT_S = 30.0
# Максимальное число попыток каждого HTTP-запроса
HTTP_RETRY_ATTEMPTS = 5
# Пауза между повторными попытками, секунд
HTTP_RETRY_DELAY_S = 10.0
# Заголовок и значение типа содержимого JSON-тела запроса
CONTENT_TYPE_HEADER = "Content-Type"
JSON_CONTENT_TYPE = "application/json"
