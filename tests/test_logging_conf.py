import logging

import pytest
import structlog

from src.logging_conf import setup_logging
from tests.fixtures.logging import (
    DEBUG_LOG_LEVEL,
    ERROR_LOG_LEVEL,
    KNOWLEDGE_SEARCH_DEBUG_EVENT,
    KNOWLEDGE_SEARCH_DEBUG_RESULT,
    KNOWLEDGE_SEARCH_LOGGER,
)


def test_setup_logging_silences_faiss_and_leann() -> None:
    setup_logging()
    assert logging.getLogger("faiss").getEffectiveLevel() >= logging.WARNING
    assert logging.getLogger("leann").getEffectiveLevel() >= logging.WARNING


def test_setup_logging_hides_structlog_debug_when_level_is_error(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr("src.logging_conf.config.LOG_LEVEL", ERROR_LOG_LEVEL)
    setup_logging()
    structlog.getLogger(KNOWLEDGE_SEARCH_LOGGER).debug(
        KNOWLEDGE_SEARCH_DEBUG_EVENT,
        result=KNOWLEDGE_SEARCH_DEBUG_RESULT,
    )
    captured = capsys.readouterr()
    assert KNOWLEDGE_SEARCH_DEBUG_EVENT not in captured.out
    assert KNOWLEDGE_SEARCH_DEBUG_EVENT not in captured.err


def test_setup_logging_emits_structlog_debug_when_level_is_debug(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr("src.logging_conf.config.LOG_LEVEL", DEBUG_LOG_LEVEL)
    setup_logging()
    structlog.getLogger(KNOWLEDGE_SEARCH_LOGGER).debug(
        KNOWLEDGE_SEARCH_DEBUG_EVENT,
        result=KNOWLEDGE_SEARCH_DEBUG_RESULT,
    )
    captured = capsys.readouterr()
    output = captured.out + captured.err
    assert KNOWLEDGE_SEARCH_DEBUG_EVENT in output
    assert KNOWLEDGE_SEARCH_DEBUG_RESULT in output
