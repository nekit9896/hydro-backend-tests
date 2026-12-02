# hydro-backend-tests

Автотесты **Гидроуклона** (часть СДКУ "ЭВОСКАДА", контроль нефтепроводов):
интеграционные, системные и сценарные тесты на микросервисы
`hydro-calculation` и `hydro-history-and-model`.

## Структура

```
hydro-backend-tests/
├── integr_hydro_calc_tests/       интеграционные тесты hydro-calculation
├── integr_hydro_mod_hist_tests/   интеграционные тесты hydro-history-and-model
├── system_tests/                  системные тесты (связка микросервисов)
├── conftest.py                    общий conftest
├── .env.example                   шаблон переменных стенда (секреты - GitLab CI variables)
└── .clinerules/                   правила работы (версионируются в git)
```

## Архитектура автоматизации

Слои: клиенты → модели (датаклассы/pydantic) → конфиги/датасеты → сценарии →
функции тестов (декорирование/запуск) → утилиты; conftest общий + отдельный у
интеграционных и системных наборов. Эталон реализации - проект `training`.

- **Инструменты** (клиенты HTTP/WS, менеджеры соединений, generic-утилиты) -
  в отдельном репозитории `sdku-test-tools`, доставляются Docker-образом
  **`evoscada_docker/sdku_test_tools:<semver>`** (решение D-2026-11-19:
  wheel/PyPI-публикации нет; локально - `pip install -e ../sdku-test-tools`).
- **Всё доменное** (сценарии, фикстуры, тестовые данные, конфигурация стенда,
  маркеры) - здесь.

## Документация

Карта документации проекта: **`../docs/README.md`** (тест-планы, описания
сервисов, журнал решений). Источник истины по кейсам - `../docs/test-plans/`.
Каждый тест помечается ID кейса из тест-плана: `@pytest.mark.case_conflu("HY-CALC-014")`.

## Запуск

**Тесты запускаются только из CI/CD** (GitLab CI, проект `evoscada`).
Локальная машина используется только для написания кода.

```
pytest integr_hydro_calc_tests -m integration -q
pytest system_tests -m system -q
pytest -m scenario -q
pytest -q
```

## Конфигурация и секреты

Переменные стенда - в `.env` (шаблон: `.env.example`). Реальные значения
приходят из **GitLab CI variables** и в git не попадают.

## Версии

Все зависимости зафиксированы в `pyproject.toml` / `poetry.lock`; обновлять
их по своей инициативе не нужно. Прогоны идут в образе
`evoscada_docker/sdku_test_tools:<semver>` (собирается CI репозитория
`sdku-test-tools`, см. его `Dockerfile`); этот репозиторий не пакуется.
