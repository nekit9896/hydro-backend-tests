"""Стенды автотестов: адреса сервисов и подстановка URL из STAND.

Хост сервиса строится по единой формуле <сервис>.<имя стенда>.scada.local.
"""

from __future__ import annotations

import os
from typing import Dict, Optional

from sdku_test_tools.utils.errors import ConfigError

# Переменная окружения с именем стенда (обязательна для запуска тестов)
STAND_ENV = "STAND"

# Схема URL сервисов стенда
STAND_SCHEME = "https"

# Домен, к которому относится имя стенда в хосте сервиса
STAND_HOST_SUFFIX = ".scada.local"

# Названия сервисов
SERVICE_HMI_BACKEND = "hmi-backend"
SERVICE_HYDRO_CALCULATION = "hydro-calculation"
SERVICE_HYDRO_HISTORY_AND_MODEL = "hydro-history-and-model"
SERVICE_ALARM_SERVICE = "alarm-service"
SERVICE_DATA_MANAGER = "data-manager"
SERVICE_CSPA_IMPEXP = "cspa-impexp"

# Переменные окружения с URL сервисов, используемых подготовкой конфигурации стенда
DATA_MANAGER_URL_ENV = "DATA_MANAGER_URL"
CSPA_IMPEXP_URL_ENV = "CSPA_IMPEXP_URL"

# Соответствие переменных окружения URL сервисов именам сервисов
URL_ENV_BY_SERVICE: Dict[str, str] = {
    "HMI_BACKEND_URL": SERVICE_HMI_BACKEND,
    "WS_URL": SERVICE_HMI_BACKEND,
    "HYDRO_CALC_URL": SERVICE_HYDRO_CALCULATION,
    "HYDRO_HIST_URL": SERVICE_HYDRO_HISTORY_AND_MODEL,
    "ALARM_SERVICE_URL": SERVICE_ALARM_SERVICE,
    DATA_MANAGER_URL_ENV: SERVICE_DATA_MANAGER,
    CSPA_IMPEXP_URL_ENV: SERVICE_CSPA_IMPEXP,
}


def get_stand() -> str:
    """Возвращает имя стенда из STAND без краевых пробелов; пусто или нет - ConfigError."""
    raw = os.environ.get(STAND_ENV, "")
    stand = raw.strip()
    if not stand:
        raise ConfigError(
            f"Не задана обязательная переменная {STAND_ENV} (например, dev-03)",
            context={"variable": STAND_ENV},
        )
    return stand


def resolve_stand_host(stand: Optional[str] = None) -> str:
    """Возвращает хост стенда по формуле <имя стенда>.scada.local.

    Без аргумента имя стенда берется из STAND. Пустое имя стенда - ConfigError.
    """
    stand_name = get_stand() if stand is None else stand.strip()
    if not stand_name:
        raise ConfigError(
            f"Не задана обязательная переменная {STAND_ENV}",
            context={"variable": STAND_ENV},
        )
    return f"{stand_name.lower()}{STAND_HOST_SUFFIX}"


def build_service_url(service: str, path: str = "") -> str:
    """Строит https-URL сервиса на стенде из STAND по формуле с необязательным путем."""
    return _build_service_url(service, resolve_stand_host(), path)


def get_service_url(env_name: str) -> str:
    """Возвращает непустой URL сервиса из переменной окружения; пусто или нет - ConfigError."""
    url = (os.environ.get(env_name) or "").strip()
    if not url:
        raise ConfigError(
            f"Не задан URL сервиса в переменной {env_name}; задайте переменную или стенд {STAND_ENV}",
            context={"variable": env_name},
        )
    return url.rstrip("/")


def apply_stand_env() -> None:
    """Заполняет пустые URL-переменные сервисов по стенду из STAND.

    Если STAND не задан или пуст, ничего не делает. Явно заданные значения
    переменных (из .env или CI) имеют приоритет и не перезаписываются.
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
