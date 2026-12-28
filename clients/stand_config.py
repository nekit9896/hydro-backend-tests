"""Скачивание конфигурации тегов из TestOps и её загрузка в cspa-impexp."""

from __future__ import annotations

from typing import Any, List, Mapping, Optional, Tuple
from urllib.parse import quote

import requests
from sdku_test_tools.clients.http_client import HttpClient
from sdku_test_tools.constants import HTTP_SUCCESS_STATUS_MAX, HTTP_SUCCESS_STATUS_MIN
from sdku_test_tools.utils.errors import SdkuToolsError
from sdku_test_tools.utils.tls import disable_verification

from constants import stand as stand_const
from constants import stand_config as stand_config_const
from constants import testops as testops_const
from utils.helpers import stand_config_helpers as helpers


class StandConfigError(SdkuToolsError):
    """Неуспешный ответ сервиса при подготовке конфигурации стенда по умолчанию."""


class StandConfigClient:
    """Выполняет обмен со стендом для заполнения тегов конфигурации по умолчанию."""

    def __init__(
        self,
        testops_client: HttpClient,
        data_manager_client: HttpClient,
        impexp_base_url: str,
        *,
        timeout_s: float = stand_config_const.HTTP_TIMEOUT_S,
        impexp_session: Optional[Any] = None,
    ) -> None:
        """Сохраняет GET-клиенты сервисов, адрес загрузки и таймаут запросов подготовки."""
        self._testops_client = testops_client
        self._data_manager_client = data_manager_client
        self._impexp_url = f"{impexp_base_url.rstrip('/')}{stand_config_const.IMPEXP_TAG_VALUES_PATH}"
        self._timeout_s = timeout_s
        self._impexp_session: Any = impexp_session if impexp_session is not None else requests.Session()
        disable_verification(self._impexp_session)

    def download_default_records(self, project_name: str) -> Tuple[Any, List[Any]]:
        """Скачивает файл дефолтных значений тегов проекта из TestOps и возвращает его id и записи."""
        expected_filename = helpers.default_tag_values_filename(project_name)
        attachments_path = stand_config_const.TESTOPS_ATTACHMENTS_PATH.format(
            case_id=stand_config_const.TESTOPS_CASE_ID_TNSVHYDRO_VALUES
        )
        attachments_payload = self._get_json(
            self._testops_client,
            attachments_path,
            description="список вложений тест-кейса TestOps",
        )
        attachment_id = helpers.select_attachment_id(
            attachments_payload,
            expected_filename=expected_filename,
            case_id=stand_config_const.TESTOPS_CASE_ID_TNSVHYDRO_VALUES,
        )
        attachment_path = stand_config_const.TESTOPS_ATTACHMENT_PATH.format(
            case_id=stand_config_const.TESTOPS_CASE_ID_TNSVHYDRO_VALUES,
            attachment_id=quote(str(attachment_id), safe=""),
        )
        download_params = {
            stand_config_const.TESTOPS_ATTACHMENT_DOWNLOAD_PARAM: stand_config_const.TESTOPS_ATTACHMENT_DOWNLOAD_VALUE,
        }
        records_payload = self._get_json(
            self._testops_client,
            attachment_path,
            description=f"вложение дефолтных значений {expected_filename} тест-кейса TestOps",
            params=download_params,
        )
        records = helpers.validate_default_config_records(records_payload)
        return attachment_id, records

    def find_project_id(self, project_name: str) -> Any:
        """Проверяет наличие проекта в data-manager и возвращает его id."""
        payload = self._get_json(
            self._data_manager_client,
            stand_config_const.DATA_MANAGER_PROJECTS_PATH,
            description="список проектов data-manager",
        )
        return helpers.find_project_id(payload, project_name)

    def upload_default_records(self, records: List[Any]) -> List[str]:
        """Загружает записи значений тегов в cspa-impexp и возвращает сообщения сервиса."""
        path = stand_config_const.IMPEXP_TAG_VALUES_PATH
        response = self._send_upload_request(records)
        payload = self._parse_success_response(
            response,
            method="PUT",
            path=path,
            description="загрузка значений тегов по умолчанию в cspa-impexp",
        )
        return helpers.validate_upload_messages(payload)

    def _get_json(
        self,
        client: HttpClient,
        path: str,
        *,
        description: str,
        params: Optional[Mapping[str, Any]] = None,
    ) -> Any:
        """Выполняет GET, проверяет статус 2xx и разбирает JSON-тело ответа."""
        response = client.get(path, params=params, timeout_s=self._timeout_s)
        return self._parse_success_response(response, method="GET", path=path, description=description)

    def _send_upload_request(self, records: List[Any]) -> Any:
        """Отправляет PUT в cspa-impexp, не раскрывая тело запроса и URL в ошибке."""
        path = stand_config_const.IMPEXP_TAG_VALUES_PATH
        try:
            return self._impexp_session.request(
                "PUT",
                self._impexp_url,
                json=records,
                headers={stand_config_const.CONTENT_TYPE_HEADER: stand_config_const.JSON_CONTENT_TYPE},
                timeout=self._timeout_s,
                allow_redirects=False,
            )
        except requests.RequestException as error:
            error_type = type(error).__name__
        raise StandConfigError(
            f"Загрузка значений тегов по умолчанию в cspa-impexp: ошибка HTTP-запроса PUT {path} ({error_type})",
            context={"method": "PUT", "path": path, "reason": error_type},
        )

    def _parse_success_response(self, response: Any, *, method: str, path: str, description: str) -> Any:
        """Проверяет статус ответа 2xx и декодирует его JSON-тело."""
        if not HTTP_SUCCESS_STATUS_MIN <= response.status_code < HTTP_SUCCESS_STATUS_MAX:
            raise StandConfigError(
                f"{description}: сервис вернул HTTP {response.status_code} на {method} {path}",
                context={"method": method, "path": path, "status_code": response.status_code},
            )
        return helpers.decode_json_body(response.content, source=description)


def build_stand_config_client() -> StandConfigClient:
    """Создаёт клиент по URL сервисов из окружения после подстановки URL по STAND."""
    timeout_s = stand_config_const.HTTP_TIMEOUT_S
    return StandConfigClient(
        testops_client=HttpClient(_testops_base_url(), timeout_s=timeout_s),
        data_manager_client=HttpClient(
            stand_const.get_service_url(stand_const.DATA_MANAGER_URL_ENV), timeout_s=timeout_s
        ),
        impexp_base_url=stand_const.get_service_url(stand_const.CSPA_IMPEXP_URL_ENV),
        timeout_s=timeout_s,
    )


def _testops_base_url() -> str:
    """Строит https-URL TestOps по хосту из существующей конфигурации TestOps."""
    return f"{testops_const.TESTOPS_SCHEME}://{testops_const.get_testops_host()}"
