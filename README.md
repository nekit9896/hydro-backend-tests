# hydro-backend-tests

Автотесты **Гидроуклона** (часть СДКУ "ЭВОСКАДА", контроль нефтепроводов):
интеграционные, системные и сценарные тесты на микросервисы
`hydro-calculation` и `hydro-history-and-model`.

## Структура

```
hydro-backend-tests/
├── conftest.py                    общий conftest: конфиг-движок, маркеры, Allure, --case
├── scripts/                       служебные скрипты запуска
│   └── run_tests.py               CI-запуск pytest: публикация отчета в TestOps и ссылка на прогон
├── configs/                       конфиги-варианты проверок (датаклассы, *_CONFIG)
│   ├── base.py                    BaseCaseConfig, действия, точки контроля
│   └── <вид>/<алгоритм>.py            integration/hydro_calc, integration/hydro_mod_hist, system
├── scenarios/                     сценарии тем (действия + проверки, allure-шаги)
│   ├── runner.py                  общий раннер действий и точек контроля
│   └── <вид>/<алгоритм>.py            hydro_calc, hydro_mod_hist, system
├── models/                        доменные модели сообщений и ответов API
├── constants/                     тайминги, константы стенда (без магических чисел)
│   ├── stand.py                   словарь стендов, URL сервисов и подстановка по STAND
│   └── testops.py                 константы публикации отчета в TestOps
├── utils/                         доменные утилиты (asserts, парсеры)
├── integr_hydro_calc_tests/       интеграционные тесты hydro-calculation (+ свой conftest)
├── integr_hydro_mod_hist_tests/   интеграционные тесты hydro-history-and-model (+ conftest)
├── system_tests/                  системные тесты (связка микросервисов) (+ conftest)
├── docs/architecture.md           слои, конвенции, маптаблица «кейс → файлы»
└── .env.example                   шаблон переменных стенда (секреты - GitLab CI variables)
```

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

Тесты запускаются вручную через **Run pipeline** в GitLab CI: в пайплайне
задаётся обязательная переменная `STAND` (имя стенда, например `dev03`);
`DESCRIPTION` (описание прогона) и `TESTOPS_HOST` (переопределение хоста
TestOps) необязательны. Тестовая джоба `integration_hydro_calc` стартует
автоматически в этом пайплайне; падение тестов переводит пайплайн в failed. На
push, merge request, тег и по расписанию тестовых джоб нет; повторов у
тестовой джобы нет. Автозапуск тестов настроен только для unit-тестов `sdku-test-tools` (в их репозитории).

Словарь стендов - `constants/stand.py`;
новый стенд добавляется записью в `STAND_HOSTS`. При заданном `STAND` URL
сервисов (`HYDRO_CALC_URL`, `HYDRO_HIST_URL`, `HMI_BACKEND_URL`,
`ALARM_SERVICE_URL`, `WS_URL`) подставляются автоматически как
`https://<сервис>.<хост стенда>`; `WS_URL` - https-базовый URL `hmi-backend`
(клиент сам переводит схему в wss). Явно заданные значения имеют приоритет и
не перезаписываются.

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
  пуста; `retry: 0`.
- **`integration_hydro_calc`** - интеграционные тесты hydro-calculation
  (`PYTEST_ARGS: "integr_hydro_calc_tests -m integration -q"`); запускается
  только в пайплайне ручного Run pipeline (`CI_PIPELINE_SOURCE == "web"`), на
  push/MR/tag и по расписанию джобы нет.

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
