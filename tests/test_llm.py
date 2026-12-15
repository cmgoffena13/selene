import json
import urllib.error
from typing import Self

import pytest

from src.core.llm import ensure_ollama_reachable, get_llm, thinking_values
from tests.fixtures.llm import (
    BOOLEAN_THINK_VALUES,
    LEVEL_THINK_VALUES,
    OLLAMA_CHAT_URL,
    OUTPUT_SCHEMA,
    REPLY,
    USER_MESSAGE,
)
from tests.fixtures.settings import DEFAULT_OLLAMA_HOST, DEFAULT_OLLAMA_MODEL


def test_ensure_ollama_reachable_accepts_a_live_host(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    class Response:
        def read(self) -> bytes:
            return b"Ollama is running"

        def __enter__(self) -> Self:
            return self

        def __exit__(self, *_args: object) -> bool:
            return False

    monkeypatch.setattr(
        "src.core.llm.urllib.request.urlopen",
        lambda _request, **_kwargs: Response(),
    )
    ensure_ollama_reachable(DEFAULT_OLLAMA_HOST)


def test_ensure_ollama_reachable_raises_when_unreachable(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def fail(_request: object, **_kwargs: object) -> object:
        raise urllib.error.URLError("connection refused")

    monkeypatch.setattr("src.core.llm.urllib.request.urlopen", fail)
    with pytest.raises(ConnectionError, match="Ollama is not reachable"):
        ensure_ollama_reachable(DEFAULT_OLLAMA_HOST)


def test_ensure_ollama_reachable_refuses_a_non_http_host() -> None:
    with pytest.raises(ValueError, match="Refusing non-HTTP Ollama host"):
        ensure_ollama_reachable("file:///tmp")


def test_get_llm_checks_ollama_reachability(monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[str] = []

    def record(host: str) -> None:
        calls.append(host)
        raise ConnectionError("Ollama is not reachable")

    monkeypatch.setattr("src.core.llm.config.OLLAMA_HOST", DEFAULT_OLLAMA_HOST)
    monkeypatch.setattr("src.core.llm.ensure_ollama_reachable", record)
    with pytest.raises(ConnectionError, match="Ollama is not reachable"):
        get_llm()
    assert calls == [DEFAULT_OLLAMA_HOST]


def test_get_llm_targets_local_ollama(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("src.core.llm.config.OLLAMA_HOST", DEFAULT_OLLAMA_HOST)
    monkeypatch.setattr("src.core.llm.config.OLLAMA_MODEL", DEFAULT_OLLAMA_MODEL)
    captured_url = ""
    captured_body = ""
    captured_headers: dict[str, str] = {}

    def fake_send(url: str, data: bytes, headers: dict[str, str]) -> dict[str, object]:
        nonlocal captured_url, captured_body, captured_headers
        captured_url = url
        captured_body = data.decode()
        captured_headers = headers
        return {"message": {"content": REPLY}, "done": True, "done_reason": "stop"}

    llm = get_llm()
    monkeypatch.setattr(llm, "_send_request", fake_send)
    result = llm.call([{"role": "user", "content": USER_MESSAGE}])
    assert llm.default_params["ollama_url"] == DEFAULT_OLLAMA_HOST
    assert llm.service == "ollama"
    assert llm.model == DEFAULT_OLLAMA_MODEL
    assert result == [REPLY]
    assert captured_url == OLLAMA_CHAT_URL
    assert "Authorization" not in captured_headers
    body = json.loads(captured_body)
    assert body["model"] == DEFAULT_OLLAMA_MODEL
    assert "format" not in body


def test_get_llm_sends_schema_as_json_format(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("src.core.llm.config.OLLAMA_HOST", DEFAULT_OLLAMA_HOST)
    monkeypatch.setattr("src.core.llm.config.OLLAMA_MODEL", DEFAULT_OLLAMA_MODEL)
    captured_body = ""

    def fake_send(_url: str, data: bytes, _headers: dict[str, str]) -> dict[str, object]:
        nonlocal captured_body
        captured_body = data.decode()
        return {"message": {"content": REPLY}, "done": True, "done_reason": "stop"}

    llm = get_llm(json_mode=True, output_schema=OUTPUT_SCHEMA)
    monkeypatch.setattr(llm, "_send_request", fake_send)
    llm.call([{"role": "user", "content": USER_MESSAGE}])
    assert json.loads(captured_body)["format"] == OUTPUT_SCHEMA


def test_get_llm_sends_json_mode_without_schema(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("src.core.llm.config.OLLAMA_HOST", DEFAULT_OLLAMA_HOST)
    monkeypatch.setattr("src.core.llm.config.OLLAMA_MODEL", DEFAULT_OLLAMA_MODEL)
    captured_body = ""

    def fake_send(_url: str, data: bytes, _headers: dict[str, str]) -> dict[str, object]:
        nonlocal captured_body
        captured_body = data.decode()
        return {"message": {"content": REPLY}, "done": True, "done_reason": "stop"}

    llm = get_llm(json_mode=True)
    monkeypatch.setattr(llm, "_send_request", fake_send)
    llm.call([{"role": "user", "content": USER_MESSAGE}])
    assert json.loads(captured_body)["format"] == "json"


def test_get_llm_passes_think_true_when_the_model_allows_it(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr("src.core.llm.thinking_values", lambda _host, _model: BOOLEAN_THINK_VALUES)
    llm = get_llm(think=True)
    assert llm.default_params["think"] is True


def test_get_llm_uses_high_when_the_model_rejects_true(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr("src.core.llm.config.OLLAMA_HOST", DEFAULT_OLLAMA_HOST)
    monkeypatch.setattr("src.core.llm.config.OLLAMA_MODEL", DEFAULT_OLLAMA_MODEL)
    monkeypatch.setattr("src.core.llm.thinking_values", lambda _host, _model: LEVEL_THINK_VALUES)
    captured_body = ""

    def fake_send(_url: str, data: bytes, _headers: dict[str, str]) -> dict[str, object]:
        nonlocal captured_body
        captured_body = data.decode()
        return {"message": {"content": REPLY}, "done": True, "done_reason": "stop"}

    llm = get_llm(think=True)
    monkeypatch.setattr(llm, "_send_request", fake_send)
    llm.call([{"role": "user", "content": USER_MESSAGE}])
    assert json.loads(captured_body)["think"] == "high"


def test_get_llm_keeps_think_false(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("src.core.llm.thinking_values", lambda _host, _model: LEVEL_THINK_VALUES)
    llm = get_llm(think=False)
    assert llm.default_params["think"] is False


def test_thinking_values_refuses_a_non_http_host() -> None:
    with pytest.raises(ValueError, match="Refusing non-HTTP Ollama host"):
        thinking_values("file:///tmp", DEFAULT_OLLAMA_MODEL)


def test_thinking_values_reads_the_show_payload(monkeypatch: pytest.MonkeyPatch) -> None:
    class Response:
        def read(self) -> bytes:
            return json.dumps({"thinking": {"values": LEVEL_THINK_VALUES}}).encode()

        def __enter__(self) -> Self:
            return self

        def __exit__(self, *_args: object) -> bool:
            return False

    monkeypatch.setattr("src.core.llm.urllib.request.urlopen", lambda _request: Response())
    assert thinking_values(DEFAULT_OLLAMA_HOST, DEFAULT_OLLAMA_MODEL) == LEVEL_THINK_VALUES
