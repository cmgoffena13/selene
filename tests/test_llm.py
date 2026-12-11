import json

import pytest

from src.core.llm import get_llm
from tests.fixtures.llm import OLLAMA_CHAT_URL, REPLY, USER_MESSAGE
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
    assert json.loads(captured_body)["model"] == DEFAULT_OLLAMA_MODEL
