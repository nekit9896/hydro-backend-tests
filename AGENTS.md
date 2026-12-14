# hydro-backend-tests — точка входа

Автотесты **Гидроуклона** (СДКУ «ЭВОСКАДА»): интеграционные, системные и
сценарные тесты на микросервисы `hydro-calculation` и
`hydro-history-and-model`. Правила агентов — `.clinerules/` (канон — в
`../docs/.clinerules/`); скиллы — `.cline/skills/` (канон — в `../docs/skills/`).

## Команды

```
pytest integr_hydro_calc_tests -m integration -q      # интеграционные hydro-calculation
pytest integr_hydro_mod_hist_tests -m integration -q  # интеграционные hydro-history-and-model
pytest system_tests -m system -q                      # системные
pytest -m scenario -q                                 # сценарные (E2E)
pytest --case HY-CALC-014 -q                          # тесты кейса каталога
black --check . && isort --check-only . && flake8     # линт (как в CI)
```

Команды запускаются в CI; локально тесты бэкенда не гоняются
(`.clinerules/00-core.md`). Отчёт по задаче всегда содержит команды для
прогона в CI.

## Структура

| Папка | Что там | Карта |
|---|---|---|
| `configs/` | конфиги проверок (`*_CONFIG`) | `configs/AGENTS.md` |
| `scenarios/` | сценарии (действия + проверки) | `scenarios/AGENTS.md` |
| `integr_*_tests/`, `system_tests/` | pytest-тесты | `integr_hydro_calc_tests/AGENTS.md` (общий паттерн) |
| `models/`, `constants/`, `utils/` | доменные модели, константы, утилиты | кратко в `docs/architecture.md` |

Добавление проверки — конвейер «конфиг → сценарий → тест»: скилл
`new-test-case` (вызов `/new-test-case`).