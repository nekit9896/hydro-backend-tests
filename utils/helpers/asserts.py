"""Проверки шагов тестов на assertpy: единые сообщения и allure-обертка.

Пример использования в сценарии:

    StepCheck("Проверка расчетного напора", "Head").actual(head).expected(exp).is_close_to(exp, 0.5)

Мягкие проверки (не прерывают шаг, собирают ошибки):

    with SoftAssertions() as soft:
        StepCheck("Проверка X", "x", failures=soft).actual(x).expected(1).equal_to()
"""

from __future__ import annotations

from typing import Any, List, Optional

import allure
from assertpy import assert_that


class SoftAssertions:
    """Контекст мягких проверок: ошибки собираются, прикрепляются к Allure и поднимаются в конце."""

    def __init__(self) -> None:
        self.failures: List[str] = []

    def __enter__(self) -> List[str]:
        """Возвращает список для накопления ошибок."""
        return self.failures

    def __exit__(self, exc_type: Any, exc_val: Any, exc_tb: Any) -> Optional[bool]:
        """При наличии собранных ошибок прикрепляет их к отчету и поднимает ошибку."""
        if exc_type is not None:
            return False
        if not self.failures:
            return False
        joined = "\n\n".join(self.failures)
        allure.attach(joined, name="soft assertion failures", attachment_type=allure.attachment_type.TEXT)
        raise AssertionError("Soft assertion failures:\n\n" + joined)


class StepCheck:
    """Обертка проверки: открывает allure.step и формирует единое сообщение об ошибке."""

    def __init__(self, check_step: str, field_name: str, failures: Optional[List[str]] = None) -> None:
        """Запоминает название шага проверки, имя поля и накопитель мягких ошибок."""
        self.check_step = check_step
        self._field_name = field_name
        self._expected: Any = None
        self._actual: Any = None
        self._failures = failures

    def expected(self, value: Any) -> "StepCheck":
        """Задает ожидаемое значение (цепочка вызовов)."""
        self._expected = value
        return self

    def actual(self, value: Any) -> "StepCheck":
        """Задает фактическое значение (цепочка вызовов)."""
        self._actual = value
        return self

    def _msg(self, exp: Any, act: Any) -> str:
        """Собирает сообщение: ожидание и факт по одной строке на поле."""
        return f"{self.check_step}\nОжидаемый результат: {self._field_name} = {exp}\nФактический результат: {self._field_name} = {act}"

    def _run(self, check: Any) -> None:
        """Выполняет проверку; при ошибке ведет себя мягко или жестко по настройке."""
        with allure.step(self.check_step):
            try:
                check()
            except AssertionError as err:
                text = str(err)
                if self._failures is None:
                    raise
                self._failures.append(text)

    def equal_to(self) -> None:
        """Проверка равенства actual и expected."""
        exp, act = self._expected, self._actual
        self._run(lambda: assert_that(act).described_as(self._msg(exp, act)).is_equal_to(exp))

    def is_not_equal_to(self) -> None:
        """Проверка неравенства actual и expected."""
        exp, act = self._expected, self._actual
        self._run(lambda: assert_that(act).described_as(self._msg(exp, act)).is_not_equal_to(exp))

    def is_close_to(self, expected: Any, tolerance: float) -> None:
        """Проверка числа с допуском: |actual - expected| <= tolerance."""
        act = self._actual
        self._run(
            lambda: assert_that(abs(act - expected))
            .described_as(self._msg(f"{expected} (+-{tolerance})", act))
            .is_less_than_or_equal_to(tolerance)
        )

    def is_true(self) -> None:
        """Проверка, что actual истинно."""
        act = self._actual
        self._run(lambda: assert_that(act).described_as(self._msg(True, act)).is_true())

    def is_false(self) -> None:
        """Проверка, что actual ложно."""
        act = self._actual
        self._run(lambda: assert_that(act).described_as(self._msg(False, act)).is_false())

    def is_none(self) -> None:
        """Проверка, что actual отсутствует."""
        act = self._actual
        self._run(lambda: assert_that(act).described_as(self._msg(None, act)).is_none())

    def is_not_none(self) -> None:
        """Проверка, что actual присутствует."""
        act = self._actual
        self._run(lambda: assert_that(act).described_as(self._msg("не None", act)).is_not_none())
