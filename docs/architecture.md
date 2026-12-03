# Архитектура автотестов гидроуклона

Слои, конвенции и таблица каркаса.

## Слои автоматизации (снизу вверх)

1. **Клиенты** (`sdku-test-tools`): HTTP/WS-клиенты, менеджеры соединений - транспорт, без домена.
2. **Обвязки** (`sdku_test_tools.fixtures`): конфиг-движок, `run_async`, `wait_until`,
   Allure-группировка, env-фикстура, слоты health-check/cleanup
3. **Модели** (`models/`): доменные модели сообщений и ответов API.
4. **Конфиги** (`configs/`): варианты проверок - `*_CONFIG` (датаклассы).
5. **Сценарии** (`scenarios/`): функции с allure-шагами, без pytest-маркеров;
   общий раннер действий/точек контроля - `scenarios/runner.py`.
6. **Тесты** (`<вид>_tests/`): pytest-функции - декорирование и вызов сценариев.
7. **conftest**: корневой (механика каркаса) + per-kind (вид-специфичные фикстуры).

## Конфиг = вариант проверки

- Один объект `*_CONFIG` = один вариант; тест с аннотацией `config: <КонкретныйТип>`
  параметризуется всеми вариантами типа автоматически (`id` = `suite_name`).
- `BaseCaseConfig` (frozen): `suite_name` (уникален), `case_conflu`
  (tuple ID кейсов `HY-CALC/HY-HIST/HY-SYS-NNN`), `description`, `actions`,
  `expected`, `wait_timeout_s`, `skip_reason` (вариант пропускается с причиной).
- Действия: `WriteTag(tag, value)` (записал - ждём), `ImitateTimeline(tag, steps,
  resend_interval_s)` (удержание/динамика по шагам `TimedValue(value, duration_s)`).
- Точки контроля: `ExpectedTagValue(tag, value, channel)`, `ExpectedTagChange(tag,
  channel)`; `channel ∈ {"rest", "ws"}`; `timeout_s` точки > 0 или стандарт из
  `constants/timeouts.py`. 

## Конвенции именования

| Сущность | Формат | Пример |
|---|---|---|
| Тема | snake_case, одинаковое имя в тройке файлов | `head_pressure` |
| Модуль конфигов | `configs/<вид>/<тема>.py` | `configs/integration/hydro_calc/head_pressure.py` |
| Модуль сценариев | `scenarios/<вид>/<тема>.py` | `scenarios/hydro_calc/head_pressure.py` |
| Модуль тестов | `<вид>_tests/test_<тема>.py` | `integr_hydro_calc_tests/test_head_pressure.py` |
| Переменная конфига | суффикс `_CONFIG` (автодискавер) | `HEAD_PRESSURE_NOMINAL_CONFIG` |
| `suite_name` | snake_case, уникально | `head_pressure_nominal` |
| Тест | `test_<что_произойдёт>_при_<условии>` | `test_head_pressure_при_аномальной_плотности` |
| ID кейса | каталог `docs/specs/cases/` | `HY-CALC-001` |
| Сценарий | `run_<тема>_check` | `run_head_pressure_check` |

## Маркеры и группировка отчёта

- `case_conflu` - из конфига автоматически (на каждом тест-варианте); ручная
  маркировка не требуется. Маркер `case` зарезервирован за TestOps.
- Уровневые `integration`/`system`/`scenario` - по директории теста
  (`_LEVEL_MARKER_BY_DIR` в корневом conftest - единственное место расширения).
- Allure: `parent_suite` = вид (`hydro-calc`/`hydro-mod-hist`/`system`),
  `suite` = тема, `story` = ID кейсов, parameter = `suite_name`.
- Запуск: смысловые группы - по директориям/маркерам; по кейсу - `--case`;
  одного варианта - nodeid.

## Таблица кейс каталога → файлы

Заполняется по мере появления тем; строка = кейс, ссылки на файлы тройки.
Первая живая тема появится с демо-эталоном (отложено владельцем).

| Кейс | Тема | configs | scenarios | tests | Статус |
|---|---|---|---|---|---|
| - | - | - | - | - | темы ещё не добавлены |

## Схема добавления проверки (минимум правок)

1. Новый вариант существующей темы: добавить объект `*_CONFIG` в модуль темы - **0 правок в других файлах**.
2. Новая тема: создать тройку файлов по конвенциям выше; каркас не правится.
3. Новые типы действий/точек контроля - наследники `Action`/`ExpectedResult` в
   `configs/base.py` + ветка в `scenarios/runner.py` (единственное место).
