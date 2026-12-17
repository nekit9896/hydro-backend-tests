"""Стенды автотестов: словарь стендов, адреса сервисов и подстановка URL из STAND."""

from __future__ import annotations

import os
from typing import Dict, Optional

from sdku_test_tools.utils.errors import ConfigError

# Переменная окружения с именем стенда (обязательна для запуска тестов)
STAND_ENV = "STAND"

# Схема URL сервисов стенда
STAND_SCHEME = "https"

# Словарь стендов: имя стенда -> хост
STAND_HOSTS: Dict[str, str] = {
    "dev03": "dev-03.scada.local",
}

# Названия сервисов
SERVICE_HMI_BACKEND = "hmi-backend"
SERVICE_HYDRO_CALCULATION = "hydro-calculation"
SERVICE_HYDRO_HISTORY_AND_MODEL = "hydro-history-and-model"
SERVICE_ALARM_SERVICE = "alarm-service"

# Соответствие переменных окружения URL сервисов именам сервисов
URL_ENV_BY_SERVICE: Dict[str, str] = {
    "HMI_BACKEND_URL": SERVICE_HMI_BACKEND,
    "WS_URL": SERVICE_HMI_BACKEND,
    "HYDRO_CALC_URL": SERVICE_HYDRO_CALCULATION,
    "HYDRO_HIST_URL": SERVICE_HYDRO_HISTORY_AND_MODEL,
    "ALARM_SERVICE_URL": SERVICE_ALARM_SERVICE,
}


def get_stand() -> str:
    """Возвращает имя стенда из STAND без краевых пробелов; пусто или нет - ConfigError."""
    raw = os.environ.get(STAND_ENV, "")
    stand = raw.strip()
    if not stand:
        raise ConfigError(
            f"Не задана обязательная переменная {STAND_ENV} (например, dev03)",
            context={"variable": STAND_ENV},
        )
    return stand


def resolve_stand_host(stand: Optional[str] = None) -> str:
    """Возвращает хост стенда по имени; регистр и краевые пробелы не важны.

    Без аргумента имя стенда берется из STAND. Неизвестный стенд - ConfigError
    с перечнем известных стендов.
    """
    stand_name = get_stand() if stand is None else stand.strip()
    hosts = _stand_hosts_by_name()
    host = hosts.get(stand_name.lower())
    if host is None:
        known_stands = ", ".join(sorted(hosts))
        raise ConfigError(
            f"Неизвестный стенд {stand_name!r}; известные стенды: {known_stands}",
            context={"stand": stand_name, "known_stands": known_stands},
        )
    return host


def _stand_hosts_by_name() -> Dict[str, str]:
    """Возвращает хосты стендов по нормализованным именам (регистр и пробелы не важны)."""
    hosts: Dict[str, str] = {}
    for name, host in STAND_HOSTS.items():
        hosts[name.strip().lower()] = host
    return hosts


def build_service_url(service: str, path: str = "") -> str:
    """Строит https-URL сервиса на стенде из STAND с необязательным путем."""
    return _build_service_url(service, resolve_stand_host(), path)


def apply_stand_env() -> None:
    """Заполняет пустые URL-переменные сервисов по стенду из STAND.

    Если STAND не задан или пуст, ничего не делает. Явно заданные значения
    переменных (из .env или CI) имеют приоритет и не перезаписываются.
    Неизвестный стенд - ConfigError.
    """
    raw_stand = os.environ.get(STAND_ENV, "").strip()
    if not raw_stand:
        return
    host = resolve_stand_host(raw_stand)
    for env_name, service in URL_ENV_BY_SERVICE.items():
        if (os.environ.get(env_name) or "").strip():
            continue
        os.environ[env_name] = _build_service_url(service, host)


def _build_service_url(service: str, host: str, path: str = "") -> str:
    """Строит https-URL сервиса по хосту стенда и необязательному пути."""
    base_url = f"{STAND_SCHEME}://{service}.{host}"
    return f"{base_url}{_normalize_path(path)}"


def _normalize_path(path: str) -> str:
    """Приводит путь к одному ведущему слешу и убирает двойные слеши."""
    cleaned = path.strip()
    if not cleaned:
        return ""
    normalized = "/" + cleaned.lstrip("/")
    while "//" in normalized:
        normalized = normalized.replace("//", "/")
    return normalized
