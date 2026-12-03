"""Тайминги каркаса: стандартные ожидания"""

DEFAULT_WAIT_TIMEOUT_S: float = 10.0
"""Стандартное ожидание условия"""

EVENT_WAIT_MARGIN_S: float = 5.0
"""Маржа ожидания события."""

WS_WAIT_MARGIN_S: float = 10.0
"""Маржа WS-ожидания."""

KAFKA_WAIT_MIN_S: float = 30.0
"""Минимум Kafka-ожидания."""

CHECK_POLL_INTERVAL_S: float = 0.5
"""Интервал проверки точек контроля"""
