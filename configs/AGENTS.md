# configs/ — конфиги проверок

Один объект `*_CONFIG` = один независимый прогон проверки. Наследник
`BaseCaseConfig` (`base.py`): входные данные, действия (`WriteTag`,
`ImitateTimeline`), точки контроля (`ExpectedTagValue`,
`ExpectedTagChange`), `case_conflu`, `wait_timeout_s`, `skip_reason`.

Раскладка: `configs/<вид>/<алгоритм>.py`; в файле — константы
`ALGORITHM_TITLE` и `ALGORITHM_NAME` (имя модуля алгоритма бэкенда).
`config_name` уникален среди всех конфигов. Конвейер целиком —
`../../docs/skills/new-test-case.md`.