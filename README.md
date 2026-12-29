# hydro-backend-tests

Автотесты **Гидроуклона** (часть СДКУ "ЭВОСКАДА", контроль нефтепроводов):
интеграционные, системные и сценарные тесты на микросервисы
`hydro-calculation` и `hydro-history-and-model`.

## Архитектура автоматизации

Слои: клиенты → модели (датаклассы/pydantic) → конфиги/датасеты → сценарии →
функции тестов (декорирование/запуск) → утилиты; conftest общий + отдельный у
интеграционных и системных наборов. Ориентир - тесты этого репозитория.

- **Инструменты** (клиенты HTTP/WS, менеджеры соединений, generic-утилиты) -
  в отдельном репозитории `sdku-test-tools`, доставляются Docker-образом
  `evoscada-docker.artifacts...ru/sdku-test-tools:<semver>`
- **Всё доменное** (сценарии, фикстуры, тестовые данные, конфигурация стенда,
  маркеры) - здесь.

## Написание тестов: конфиг → сценарий → тест

Похожие проверки пишутся заполнением конфига теста: один объект `*_CONFIG` = один
независимый прогон проверки со своими данными; тест с аннотацией конкретного класса
конфига автоматически получает все конфиги этого класса.

1. Конфиг (`configs/<вид>/<алгоритм>.py`): наследник `BaseCaseConfig` - входные
   данные, действия (`WriteTag`, `ImitateTimeline`), точки контроля
   (`ExpectedTagValue`, `ExpectedTagChange`), `case_conflu` (ID кейса каталога),
   тайминги (`wait_timeout_s`), `skip_reason`.
2. Сценарий (`scenarios/<вид>/<алгоритм>.py`): функция `run_<алгоритм>_check` с
   allure-шагами; действия/ожидания - из конфига и констант (`scenarios.runner`).
3. Тест (`<вид>_tests/test_<алгоритм>.py`): `def test_<что>_при_<условии>(config: <Тип>)` -
   только вызов сценария; маркеры `case_conflu` и уровневые проставляются
   автоматически.

Имена алгоритмов во всех файлах совпадают; `config_name` конфига уникально среди всех конфигов. 
В файле конфигов алгоритма задаются константы
`ALGORITHM_TITLE` и `ALGORITHM_NAME` (имя модуля алгоритма в коде бэкенда `LuDiffQAlg`) -
они попадают в отчёт Allure, чтобы бэкендер сразу видел алгоритм.

## Запуск

**Тесты запускаются только из CI/CD** (GitLab CI, проект `evoscada`).
Локальная машина используется только для написания кода.

Тестовая джоба `integration_hydro_calc` создаётся в каждом пайплайне (push,
merge request, тег, ручной Run pipeline, расписание и т.п.), но запускается пока
только вручную (`when: manual`). При запуске обязательна переменная `STAND`
(имя стенда, например `dev-03`); `DESCRIPTION` (описание прогона) и
`TESTOPS_HOST` (переопределение хоста TestOps) необязательны. 

Хост сервиса строится по единой формуле `https://<сервис>.<имя стенда>.scada.local`. 
При заданном `STAND` URL сервисов (`HYDRO_CALC_URL`, `HYDRO_HIST_URL`, `HMI_BACKEND_URL`, `ALARM_SERVICE_URL`,
`DATA_MANAGER_URL`, `CSPA_IMPEXP_URL`, `WS_URL`) подставляются автоматически.

После pytest та же джоба упаковывает `allure-results` в `allure-results.tar.gz`
и публикует архив в TestOps; ссылка на прогон печатается последней строкой
лога (`TestOps: <url>`). Если публикация не удалась (или не задан `STAND`),
последней строкой печатается ссылка на список прогонов
`https://<TESTOPS_HOST>/reports/`; ошибка публикации статус джобы не меняет.
Архив `allure-results.tar.gz` сохраняется артефактом джобы (7 дней).

```
pytest integr_hydro_calc_tests -m integration -q          # интеграционные hydro-calculation
pytest integr_hydro_mod_hist_tests -m integration -q      # интеграционные hydro-history-and-model
pytest system_tests -m system -q                          # системные
pytest -m scenario -q                                     # сценарные (E2E)
pytest -q                                                 # все виды
pytest --case HY-CALC-014 -q                              # все тесты кейса каталога
pytest integr_hydro_calc_tests/test_<алгоритм>.py::test_<имя>[suite_name] -q   # один тест
python -m scripts.run_tests integr_hydro_calc_tests -m integration -q   # как в CI: pytest + TestOps
```

## Подготовка стенда перед сессией

Перед первым тестом сессионная фикстура один раз для всех тестов гидроуклона получает
в TestOps файл дефолтных значений тегов и загружает этот JSON-массив записей значений тегов 
в `cspa-impexp` (`PUT /tag-value` с `Content-Type: application/json`). Файл
выбирается в списке вложений по полю `original_filename`; его имя строится из
имени проекта: `<проект>_tag_values.json` в нижнем регистре. 
Другие вложения игнорируются; если файла с ожидаемым именем нет или таких файлов несколько, 
сессия падает до первого теста. 
Перед загрузкой проверяется наличие проекта `TNSVHYDRO` в `data-manager`
(`GET /v1/configurator/project`); id проекта берётся из ответа.


## Конфигурация и секреты

Переменные стенда - в `.env` (шаблон: `.env.example`). Реальные значения
приходят из **GitLab CI variables** и в git не попадают.

## GitLab CI

- **`lint`** - `black --check` + `isort --check-only` + `flake8` по всему репо;
  линт-пакеты берутся из образа тулзов (линтеры самих тулзов - в CI
  `sdku-test-tools` при их пуше).
- **`smoke_image`** - стыковка образа тулзов + репы тестов: пробный импорт
  `sdku_test_tools`, `pytest --version`, `pytest --collect-only`
- **`.test-job`** - скрытый шаблон тестовых джоб: запускает
  `python -m scripts.run_tests ${PYTEST_ARGS}`, сохраняет артефакт
  `allure-results.tar.gz` (`when: always`, 7 дней), по умолчанию `PYTEST_ARGS`
  пуста; `retry: 0`, `allow_failure: false`.
- **`integration_hydro_calc`** - интеграционные тесты hydro-calculation
  (`PYTEST_ARGS: "integr_hydro_calc_tests -m integration -q"`); создаётся во
  всех пайплайнах и запускается пока только вручную (`when: manual`).

Версия инструментов фиксируется переменной `SDKU_TEST_TOOLS_TAG` в
`.gitlab-ci.yml` (переопределяется при ручном запуске пайплайна без правки
файлов). Требуемая CI variable проекта: `DOCKER_AUTH_CONFIG` (docker-config
JSON с учёткой Nexus для pull образа тулзов).

## Версии

Все зависимости зафиксированы в `pyproject.toml` / `poetry.lock`; обновлять
их по своей инициативе не нужно. Прогоны идут в образе
`evoscada-docker.artifacts...ru/sdku-test-tools:<semver>` (собирается CI
репозитория `sdku-test-tools` в `Dockerfile`); тег образа в этом
репозитории - `SDKU_TEST_TOOLS_TAG` в `.gitlab-ci.yml`. Этот репозиторий не пакуется.
