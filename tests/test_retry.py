import pytest

from src.utils import retry
from tests.fixtures.retry import FAILURE_MESSAGE, RETRY_ATTEMPTS, RETRY_DELAY, SUCCESS_VALUE


def test_retry_returns_on_success() -> None:
    @retry(attempts=RETRY_ATTEMPTS, delay=RETRY_DELAY)
    def succeed() -> str:
        return SUCCESS_VALUE

    assert succeed() == SUCCESS_VALUE


def test_retry_recovers_after_failure() -> None:
    calls = {"count": 0}

    @retry(attempts=RETRY_ATTEMPTS, delay=RETRY_DELAY)
    def flaky() -> str:
        calls["count"] += 1
        result = SUCCESS_VALUE if calls["count"] > 1 else None
        if result is None:
            raise RuntimeError(FAILURE_MESSAGE)
        return result

    assert flaky() == SUCCESS_VALUE
    assert calls["count"] == 2


def test_retry_raises_after_exhausted_attempts() -> None:
    @retry(attempts=RETRY_ATTEMPTS, delay=RETRY_DELAY)
    def fail() -> str:
        raise RuntimeError(FAILURE_MESSAGE)

    with pytest.raises(RuntimeError, match=FAILURE_MESSAGE):
        fail()


def test_retry_raises_when_attempts_are_zero() -> None:
    @retry(attempts=0, delay=RETRY_DELAY)
    def succeed() -> str:
        return SUCCESS_VALUE

    with pytest.raises(ValueError, match="Attempts must be greater than 0"):
        succeed()
