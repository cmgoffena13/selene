import http.client
import json
import urllib.error
from pathlib import Path
from typing import Self

import pytest
from thoughtflow.llm_chat import ChatError

from src.core.config import set_config_value
from src.core.llm import (
    ensure_ollama_reachable,
    get_llm,
    ollama_eval_sample,
    ollama_tokens_per_second,
)
from src.settings import get_config
from tests.fixtures.llm import (
    OLLAMA_CHAT_URL,
    OLLAMA_EVAL_COUNT,
    OLLAMA_EVAL_DURATION_NS,
    OLLAMA_EVAL_TOKENS_PER_SECOND,
    OLLAMA_NATIVE_EVAL_RESPONSE,
    OLLAMA_OPENAI_CHAT_PATH,
    OLLAMA_PREDICTED_DURATION_NS,
    OLLAMA_PREDICTED_N,
    OLLAMA_STREAM_TIMINGS_CHUNK,
    OUTPUT_SCHEMA,
    REPLY,
    THINK_EFFORT_LOW,
    THINK_EFFORT_MEDIUM,
    THINK_EFFORT_OFF,
    THINK_EFFORT_ON,
    USER_MESSAGE,
)
from tests.fixtures.settings import (
    DEFAULT_OLLAMA_HOST,
    DEFAULT_OLLAMA_MODEL,
    DEFAULT_OLLAMA_MODEL_REASONING_EFFORT,
)


def test_ollama_tokens_per_second_matches_eval_count_over_eval_duration() -> None:
    rate = ollama_tokens_per_second(OLLAMA_EVAL_COUNT, OLLAMA_EVAL_DURATION_NS)
    assert rate == OLLAMA_EVAL_TOKENS_PER_SECOND


def test_ollama_eval_sample_reads_native_eval_metrics() -> None:
    sample = ollama_eval_sample(OLLAMA_NATIVE_EVAL_RESPONSE)
    assert sample.eval_count == OLLAMA_EVAL_COUNT
    assert sample.eval_duration_ns == OLLAMA_EVAL_DURATION_NS


def test_ollama_eval_sample_reads_openai_stream_timings() -> None:
    sample = ollama_eval_sample(OLLAMA_STREAM_TIMINGS_CHUNK)
    assert sample.eval_count == OLLAMA_PREDICTED_N
    assert sample.eval_duration_ns == OLLAMA_PREDICTED_DURATION_NS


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

    monkeypatch.setattr(get_config(), "OLLAMA_HOST", DEFAULT_OLLAMA_HOST)
    monkeypatch.setattr("src.core.llm.ensure_ollama_reachable", record)
    with pytest.raises(ConnectionError, match="Ollama is not reachable"):
        get_llm()
    assert calls == [DEFAULT_OLLAMA_HOST]


def test_get_llm_targets_local_ollama(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(get_config(), "OLLAMA_HOST", DEFAULT_OLLAMA_HOST)
    monkeypatch.setattr(get_config(), "OLLAMA_MODEL", DEFAULT_OLLAMA_MODEL)
    monkeypatch.setattr(
        get_config(),
        "OLLAMA_MODEL_REASONING_EFFORT",
        DEFAULT_OLLAMA_MODEL_REASONING_EFFORT,
    )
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
    monkeypatch.setattr(get_config(), "OLLAMA_HOST", DEFAULT_OLLAMA_HOST)
    monkeypatch.setattr(get_config(), "OLLAMA_MODEL", DEFAULT_OLLAMA_MODEL)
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
    monkeypatch.setattr(get_config(), "OLLAMA_HOST", DEFAULT_OLLAMA_HOST)
    monkeypatch.setattr(get_config(), "OLLAMA_MODEL", DEFAULT_OLLAMA_MODEL)
    captured_body = ""

    def fake_send(_url: str, data: bytes, _headers: dict[str, str]) -> dict[str, object]:
        nonlocal captured_body
        captured_body = data.decode()
        return {"message": {"content": REPLY}, "done": True, "done_reason": "stop"}

    llm = get_llm(json_mode=True)
    monkeypatch.setattr(llm, "_send_request", fake_send)
    llm.call([{"role": "user", "content": USER_MESSAGE}])
    assert json.loads(captured_body)["format"] == "json"


def test_get_llm_sends_configured_reasoning_effort(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(get_config(), "OLLAMA_HOST", DEFAULT_OLLAMA_HOST)
    monkeypatch.setattr(get_config(), "OLLAMA_MODEL", DEFAULT_OLLAMA_MODEL)
    monkeypatch.setattr(get_config(), "OLLAMA_MODEL_REASONING_EFFORT", THINK_EFFORT_MEDIUM)
    captured_body = ""

    def fake_send(_url: str, data: bytes, _headers: dict[str, str]) -> dict[str, object]:
        nonlocal captured_body
        captured_body = data.decode()
        return {"message": {"content": REPLY}, "done": True, "done_reason": "stop"}

    llm = get_llm()
    monkeypatch.setattr(llm, "_send_request", fake_send)
    llm.call([{"role": "user", "content": USER_MESSAGE}])
    assert json.loads(captured_body)["think"] == THINK_EFFORT_MEDIUM


def test_get_llm_sends_high_reasoning_effort(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(get_config(), "OLLAMA_HOST", DEFAULT_OLLAMA_HOST)
    monkeypatch.setattr(get_config(), "OLLAMA_MODEL", DEFAULT_OLLAMA_MODEL)
    monkeypatch.setattr(get_config(), "OLLAMA_MODEL_REASONING_EFFORT", THINK_EFFORT_ON)
    captured_body = ""

    def fake_send(_url: str, data: bytes, _headers: dict[str, str]) -> dict[str, object]:
        nonlocal captured_body
        captured_body = data.decode()
        return {"message": {"content": REPLY}, "done": True, "done_reason": "stop"}

    llm = get_llm()
    monkeypatch.setattr(llm, "_send_request", fake_send)
    llm.call([{"role": "user", "content": USER_MESSAGE}])
    assert json.loads(captured_body)["think"] == THINK_EFFORT_ON


def test_get_llm_sends_low_reasoning_effort(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(get_config(), "OLLAMA_HOST", DEFAULT_OLLAMA_HOST)
    monkeypatch.setattr(get_config(), "OLLAMA_MODEL", DEFAULT_OLLAMA_MODEL)
    monkeypatch.setattr(get_config(), "OLLAMA_MODEL_REASONING_EFFORT", THINK_EFFORT_LOW)
    captured_body = ""

    def fake_send(_url: str, data: bytes, _headers: dict[str, str]) -> dict[str, object]:
        nonlocal captured_body
        captured_body = data.decode()
        return {"message": {"content": REPLY}, "done": True, "done_reason": "stop"}

    llm = get_llm()
    monkeypatch.setattr(llm, "_send_request", fake_send)
    llm.call([{"role": "user", "content": USER_MESSAGE}])
    assert json.loads(captured_body)["think"] == THINK_EFFORT_LOW


def test_get_llm_sends_none_reasoning_effort(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(get_config(), "OLLAMA_HOST", DEFAULT_OLLAMA_HOST)
    monkeypatch.setattr(get_config(), "OLLAMA_MODEL", DEFAULT_OLLAMA_MODEL)
    monkeypatch.setattr(get_config(), "OLLAMA_MODEL_REASONING_EFFORT", THINK_EFFORT_OFF)
    captured_body = ""

    def fake_send(_url: str, data: bytes, _headers: dict[str, str]) -> dict[str, object]:
        nonlocal captured_body
        captured_body = data.decode()
        return {"message": {"content": REPLY}, "done": True, "done_reason": "stop"}

    llm = get_llm()
    monkeypatch.setattr(llm, "_send_request", fake_send)
    llm.call([{"role": "user", "content": USER_MESSAGE}])
    assert json.loads(captured_body)["think"] is False


def test_get_llm_omits_think_when_reasoning_effort_is_unset(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(get_config(), "OLLAMA_HOST", DEFAULT_OLLAMA_HOST)
    monkeypatch.setattr(get_config(), "OLLAMA_MODEL", DEFAULT_OLLAMA_MODEL)
    monkeypatch.setattr(
        get_config(),
        "OLLAMA_MODEL_REASONING_EFFORT",
        DEFAULT_OLLAMA_MODEL_REASONING_EFFORT,
    )
    captured_body = ""

    def fake_send(_url: str, data: bytes, _headers: dict[str, str]) -> dict[str, object]:
        nonlocal captured_body
        captured_body = data.decode()
        return {"message": {"content": REPLY}, "done": True, "done_reason": "stop"}

    llm = get_llm()
    monkeypatch.setattr(llm, "_send_request", fake_send)
    llm.call([{"role": "user", "content": USER_MESSAGE}])
    body = json.loads(captured_body)
    assert "think" not in body
    assert "reasoning_effort" not in llm.default_params


def test_get_llm_chat_omits_reasoning_effort_when_unset(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(get_config(), "OLLAMA_HOST", DEFAULT_OLLAMA_HOST)
    monkeypatch.setattr(get_config(), "OLLAMA_MODEL", DEFAULT_OLLAMA_MODEL)
    monkeypatch.setattr(
        get_config(),
        "OLLAMA_MODEL_REASONING_EFFORT",
        DEFAULT_OLLAMA_MODEL_REASONING_EFFORT,
    )
    captured: dict[str, object] = {}

    def fake_request(
        _conn: object,
        _method: str,
        url: str,
        body: bytes | None = None,
        _headers: dict[str, str] | None = None,
        **_kwargs: object,
    ) -> None:
        captured["url"] = url
        captured["body"] = json.loads(body or b"{}")
        raise OSError("stop")

    monkeypatch.setattr(http.client.HTTPConnection, "request", fake_request)
    llm = get_llm()
    with pytest.raises(ChatError, match="stop"):
        llm.chat([{"role": "user", "content": USER_MESSAGE}])
    assert captured["url"] == OLLAMA_OPENAI_CHAT_PATH
    body = captured["body"]
    assert isinstance(body, dict)
    assert "reasoning_effort" not in body


def test_get_llm_reads_reasoning_effort_after_config_change(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("SELENE_CONFIG_DIR", str(tmp_path))
    get_config.cache_clear()
    set_config_value("OLLAMA_MODEL_REASONING_EFFORT", THINK_EFFORT_ON)
    get_config.cache_clear()
    captured_body = ""

    def fake_send(_url: str, data: bytes, _headers: dict[str, str]) -> dict[str, object]:
        nonlocal captured_body
        captured_body = data.decode()
        return {"message": {"content": REPLY}, "done": True, "done_reason": "stop"}

    llm = get_llm()
    monkeypatch.setattr(llm, "_send_request", fake_send)
    llm.call([{"role": "user", "content": USER_MESSAGE}])
    get_config.cache_clear()
    assert json.loads(captured_body)["think"] == THINK_EFFORT_ON


def test_get_llm_chat_sends_configured_reasoning_effort(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(get_config(), "OLLAMA_HOST", DEFAULT_OLLAMA_HOST)
    monkeypatch.setattr(get_config(), "OLLAMA_MODEL", DEFAULT_OLLAMA_MODEL)
    monkeypatch.setattr(get_config(), "OLLAMA_MODEL_REASONING_EFFORT", THINK_EFFORT_OFF)
    captured: dict[str, object] = {}

    def fake_request(
        _conn: object,
        _method: str,
        url: str,
        body: bytes | None = None,
        _headers: dict[str, str] | None = None,
        **_kwargs: object,
    ) -> None:
        captured["url"] = url
        captured["body"] = json.loads(body or b"{}")
        raise OSError("stop")

    monkeypatch.setattr(http.client.HTTPConnection, "request", fake_request)
    llm = get_llm()
    with pytest.raises(ChatError, match="stop"):
        llm.chat([{"role": "user", "content": USER_MESSAGE}])
    assert captured["url"] == OLLAMA_OPENAI_CHAT_PATH
    body = captured["body"]
    assert isinstance(body, dict)
    assert body["reasoning_effort"] == THINK_EFFORT_OFF
