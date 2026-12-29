"""Скачивание конфигурации тегов из TestOps и её загрузка в cspa-impexp."""

from __future__ import annotations

import time
from typing import Any, List, Mapping, Optional, Tuple
from urllib.parse import quote

import requests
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
        testops_base_url: str,
        data_manager_base_url: str,
        impexp_base_url: str,
        *,
        timeout_s: float = stand_config_const.HTTP_TIMEOUT_S,
        session: Optional[Any] = None,
    ) -> None:
        """Сохраняет адреса сервисов, session и таймаут запросов подготовки."""
        self._testops_base_url = testops_base_url.rstrip("/")
        self._data_manager_base_url = data_manager_base_url.rstrip("/")
        self._impexp_url = f"{impexp_base_url.rstrip('/')}{stand_config_const.IMPEXP_TAG_VALUES_PATH}"
        self._timeout_s = timeout_s
        self._session: Any = session if session is not None else requests.Session()
        disable_verification(self._session)

    def download_default_records(self, project_name: str) -> Tuple[Any, List[Any]]:
        """Скачивает файл дефолтных значений тегов проекта из TestOps и возвращает его id и записи."""
        expected_filename = helpers.default_tag_values_filename(project_name)
        case_id = stand_config_const.TESTOPS_CASE_ID_TNSVHYDRO_VALUES
        attachments_path = stand_config_const.TESTOPS_ATTACHMENTS_PATH.format(case_id=case_id)
        attachments_payload = self._get_json(
            self._testops_base_url,
            attachments_path,
            description="список вложений тест-кейса TestOps",
        )
        attachment_id = helpers.select_attachment_id(
            attachments_payload,
            expected_filename=expected_filename,
            case_id=case_id,
        )
        attachment_path = stand_config_const.TESTOPS_ATTACHMENT_PATH.format(
            case_id=case_id,
            attachment_id=quote(str(attachment_id), safe=""),
        )
        download_params = {
            stand_config_const.TESTOPS_ATTACHMENT_DOWNLOAD_PARAM: stand_config_const.TESTOPS_ATTACHMENT_DOWNLOAD_VALUE,
        }
        records_payload = self._get_json(
            self._testops_base_url,
            attachment_path,
            description=f"вложение дефолтных значений {expected_filename} тест-кейса TestOps",
            params=download_params,
        )
        records = helpers.validate_default_config_records(records_payload)
        return attachment_id, records

    def find_project_id(self, project_name: str) -> Any:
        """Проверяет наличие проекта в data-manager и возвращает его id."""
        payload = self._get_json(
            self._data_manager_base_url,
            stand_config_const.DATA_MANAGER_PROJECTS_PATH,
            description="список проектов data-manager",
        )
        return helpers.find_project_id(payload, project_name)

    def upload_default_records(self, records: List[Any]) -> List[str]:
        """Загружает записи значений тегов в cspa-impexp и возвращает сообщения сервиса."""
        path = stand_config_const.IMPEXP_TAG_VALUES_PATH
        response = self._send_request(
            "PUT",
            self._impexp_url,
            path=path,
            description="загрузка значений тегов по умолчанию в cspa-impexp",
            json_body=records,
            headers={stand_config_const.CONTENT_TYPE_HEADER: stand_config_const.JSON_CONTENT_TYPE},
        )
        payload = self._parse_success_response(
            response,
            description="загрузка значений тегов по умолчанию в cspa-impexp",
        )
        return helpers.validate_upload_messages(payload)

    def _get_json(
        self,
        base_url: str,
        path: str,
        *,
        description: str,
        params: Optional[Mapping[str, Any]] = None,
    ) -> Any:
        """Выполняет GET с явным verify=False, проверяет статус 2xx и разбирает JSON-тело."""
        url = f"{base_url.rstrip('/')}/{path.lstrip('/')}"
        response = self._send_request(
            "GET",
            url,
            path=path,
            description=description,
            params=params,
        )
        return self._parse_success_response(response, description=description)

    def _send_request(
        self,
        method: str,
        url: str,
        *,
        path: str,
        description: str,
        params: Optional[Mapping[str, Any]] = None,
        json_body: Any = None,
        headers: Optional[Mapping[str, str]] = None,
    ) -> Any:
        """Отправляет запрос с verify=False, проверяет статус и повторяет временные сбои.

        На каждый запрос максимум HTTP_RETRY_ATTEMPTS попыток с паузой
        HTTP_RETRY_DELAY_S между ними. Транспортные ошибки и не-2xx, кроме 4xx,
        повторяются; 4xx возвращается ошибкой сразу. После последней попытки
        поднимается StandConfigError без URL и тела запроса/ответа.
        """
        max_attempts = stand_config_const.HTTP_RETRY_ATTEMPTS
        for attempt in range(1, max_attempts + 1):
            error_type: Optional[str] = None
            try:
                response = self._session.request(
                    method,
                    url,
                    params=params,
                    json=json_body,
                    headers=headers,
                    timeout=self._timeout_s,
                    verify=False,
                )
            except requests.RequestException as error:
                error_type = type(error).__name__
            if error_type is not None:
                if attempt >= max_attempts:
                    message = f"{description}: ошибка HTTP-запроса {method} {path} ({error_type}); попыток: {attempt}"
                    raise StandConfigError(
                        message,
                        context={"method": method, "path": path, "reason": error_type},
                    )
                time.sleep(stand_config_const.HTTP_RETRY_DELAY_S)
                continue
            status_code = response.status_code
            if HTTP_SUCCESS_STATUS_MIN <= status_code < HTTP_SUCCESS_STATUS_MAX:
                return response
            if 400 <= status_code < 500:
                raise StandConfigError(
                    f"{description}: сервис вернул HTTP {status_code} на {method} {path}",
                    context={"method": method, "path": path, "status_code": status_code},
                )
            if attempt >= max_attempts:
                message = f"{description}: сервис вернул HTTP {status_code} на {method} {path}; попыток: {attempt}"
                raise StandConfigError(
                    message,
                    context={"method": method, "path": path, "status_code": status_code},
                )
            time.sleep(stand_config_const.HTTP_RETRY_DELAY_S)
        raise StandConfigError(
            f"{description}: исчерпаны попытки HTTP-запроса {method} {path}",
            context={"method": method, "path": path},
        )

    def _parse_success_response(self, response: Any, *, description: str) -> Any:
        """Декодирует JSON-тело ответа, полученного после успешной проверки статуса 2xx."""
        return helpers.decode_json_body(response.content, source=description)


def build_stand_config_client() -> StandConfigClient:
    """Создаёт клиент по URL сервисов из окружения после подстановки URL по STAND."""
    timeout_s = stand_config_const.HTTP_TIMEOUT_S
    return StandConfigClient(
        testops_base_url=_testops_base_url(),
        data_manager_base_url=stand_const.get_service_url(stand_const.DATA_MANAGER_URL_ENV),
        impexp_base_url=stand_const.get_service_url(stand_const.CSPA_IMPEXP_URL_ENV),
        timeout_s=timeout_s,
    )


def _testops_base_url() -> str:
    """Строит https-URL TestOps по хосту из существующей конфигурации TestOps."""
    return f"{testops_const.TESTOPS_SCHEME}://{testops_const.get_testops_host()}"
