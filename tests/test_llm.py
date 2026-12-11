import json

import pytest

from src.core.llm import get_llm
from tests.fixtures.llm import OLLAMA_CHAT_URL, OUTPUT_SCHEMA, REPLY, USER_MESSAGE
from tests.fixtures.settings import DEFAULT_OLLAMA_HOST, DEFAULT_OLLAMA_MODEL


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
