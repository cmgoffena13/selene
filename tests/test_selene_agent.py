import threading
from typing import ClassVar, Self

import pytest
from thoughtflow import TOOL

from src.core.agents.selene.agent import (
    DUPLICATE_TOOL_CALL_MESSAGE,
    REVEAL_INTERVAL,
    Selene,
    _RevealStreamLLM,
)
from src.core.config import read_config
from tests.fixtures.llm import (
    OLLAMA_PREDICTED_DURATION_NS,
    OLLAMA_PREDICTED_N,
    OLLAMA_STREAM_SSE,
)
from tests.fixtures.selene import (
    ASSISTANT_REPLY,
    CHAT_ASSISTANT_MESSAGE,
    CHAT_TOOL_MESSAGE,
    LLM_MESSAGES,
    PING_TOOL_ARGUMENTS,
    PING_TOOL_ARGUMENTS_WITH_DEFAULTS,
    PING_TOOL_DESCRIPTION,
    PING_TOOL_NAME,
    PING_TOOL_PARAMETERS,
    STREAM_CHUNKS,
    TOOL_CALL_JSON,
    TOOL_SCHEMA_PARAMS,
    USER_CONTEXT_SECTION,
    USER_PROMPT,
)


class _FakeWaiting:
    events: ClassVar[list[str]] = []

    def __init__(self, **_kwargs: object) -> None:
        return

    def start(self) -> None:
        self.events.append("start")

    def stop(self) -> None:
        self.events.append("stop")


class _FakeLLM:
    def __init__(
        self,
        *,
        tool_text: str | None = None,
        chat_message: dict[str, object] | None = None,
    ) -> None:
        self.stream = False
        self.calls = 0
        self.chat_calls = 0
        self.last_cancel: object = None
        self.streamed: list[bool] = []
        self.streamed_chat = False
        self.tool_text = tool_text
        self.chat_message = CHAT_ASSISTANT_MESSAGE if chat_message is None else chat_message

    def call(
        self,
        msg_list: list[dict[str, object]],
        params: dict[str, object] | None = None,
        output_schema: object = None,
        stream: bool = False,
    ) -> object:
        del msg_list, output_schema
        self.stream = stream
        self.streamed.append(stream)
        self.calls += 1
        result: object
        if self.tool_text is not None and params and params.get("tools"):
            result = iter(()) if stream else [self.tool_text]
        else:
            result = iter(STREAM_CHUNKS) if stream else [ASSISTANT_REPLY]
        return result

    def chat(
        self,
        messages: list[dict[str, object]],
        tools: object = None,
        params: object = None,
        stream: bool = False,
        cancel: object = None,
    ) -> dict[str, object]:
        del messages, tools, params
        self.chat_calls += 1
        self.streamed_chat = stream
        self.last_cancel = cancel
        result = dict(self.chat_message)
        if isinstance(cancel, threading.Event) and cancel.is_set():
            result = {
                "role": "assistant",
                "content": "",
                "tool_calls": [],
                "finish_reason": "aborted",
            }
        return result


def _patch_selene(
    monkeypatch: pytest.MonkeyPatch,
    fake: _FakeLLM,
) -> None:
    monkeypatch.setattr("src.core.agents.selene.agent.get_llm", lambda: fake)
    monkeypatch.setattr("src.core.agents.selene.agent.Waiting", _FakeWaiting)
    monkeypatch.setattr("src.core.agents.selene.agent.get_tool_list", list)


def test_reveal_stream_llm_prints_chunks(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    fake = _FakeLLM()
    slept: list[float] = []
    _FakeWaiting.events = []
    _patch_selene(monkeypatch, fake)
    monkeypatch.setattr("src.core.agents.selene.agent.time.sleep", slept.append)
    selene = Selene()
    assert isinstance(selene.llm, _RevealStreamLLM)
    result = selene.llm.call(LLM_MESSAGES)
    assert result == [ASSISTANT_REPLY]
    assert fake.stream is True
    assert fake.calls == 1
    assert capsys.readouterr().out == f"{ASSISTANT_REPLY}\n"
    assert slept == [REVEAL_INTERVAL] * len(ASSISTANT_REPLY)
    assert _FakeWaiting.events == ["start", "stop", "stop", "stop"]


def test_reveal_stream_llm_reveals_each_character(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    fake = _FakeLLM()
    seen: list[str] = []
    slept: list[float] = []
    _FakeWaiting.events = []
    _patch_selene(monkeypatch, fake)
    monkeypatch.setattr("src.core.agents.selene.agent.time.sleep", slept.append)
    selene = Selene(reveal=seen.append)
    assert isinstance(selene.llm, _RevealStreamLLM)
    result = selene.llm.call(LLM_MESSAGES)
    assert result == [ASSISTANT_REPLY]
    assert "".join(seen) == ASSISTANT_REPLY
    assert seen == list(ASSISTANT_REPLY)
    assert capsys.readouterr().out == ""
    assert slept == [REVEAL_INTERVAL] * len(ASSISTANT_REPLY)


def test_reveal_stream_llm_chat_waits_and_reveals_final_content(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    fake = _FakeLLM()
    seen: list[str] = []
    _FakeWaiting.events = []
    _patch_selene(monkeypatch, fake)
    monkeypatch.setattr("src.core.agents.selene.agent.time.sleep", lambda _seconds: None)
    selene = Selene(reveal=seen.append)
    assert isinstance(selene.llm, _RevealStreamLLM)
    result = selene.llm.chat(LLM_MESSAGES, tools=None)
    assert result["content"] == ASSISTANT_REPLY
    assert fake.chat_calls == 1
    assert fake.streamed_chat is True
    assert "".join(seen) == ASSISTANT_REPLY
    assert _FakeWaiting.events == ["start", "stop"]


def test_reveal_stream_llm_chat_passes_cancel_event_and_skips_aborted_reveal(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    fake = _FakeLLM()
    seen: list[str] = []
    _FakeWaiting.events = []
    _patch_selene(monkeypatch, fake)
    monkeypatch.setattr("src.core.agents.selene.agent.time.sleep", lambda _seconds: None)
    selene = Selene(reveal=seen.append)
    assert isinstance(selene.llm, _RevealStreamLLM)
    cancel = threading.Event()
    cancel.set()
    selene.llm.cancel_event = cancel
    result = selene.llm.chat(LLM_MESSAGES, tools=None)
    assert fake.last_cancel is cancel
    assert result.get("finish_reason") == "aborted"
    assert seen == []
    assert _FakeWaiting.events == ["start", "stop"]


def test_reveal_stream_llm_records_ollama_stream_timings(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    class FakeResponse:
        status = 200

        def __init__(self, payload: bytes) -> None:
            self._lines = payload.splitlines(keepends=True)

        def __iter__(self) -> object:
            return iter(self._lines)

        def read(self) -> bytes:
            return b"".join(self._lines)

    class FakeConnection:
        def __init__(self, *_args: object, **_kwargs: object) -> None:
            self.sock = None
            self.tf_sock = None

        def connect(self) -> None:
            return None

        def request(
            self,
            _method: str,
            _url: str,
            _body: bytes,
            _headers: dict[str, str],
        ) -> None:
            return None

        def getresponse(self) -> FakeResponse:
            return FakeResponse(OLLAMA_STREAM_SSE.encode())

        def close(self) -> None:
            return None

        def __enter__(self) -> Self:
            return self

        def __exit__(self, *_args: object) -> bool:
            return False

    seen: list[str] = []
    _FakeWaiting.events = []
    monkeypatch.setattr("src.core.agents.selene.agent.Waiting", _FakeWaiting)
    monkeypatch.setattr("src.core.agents.selene.agent.get_tool_list", list)
    monkeypatch.setattr("src.core.agents.selene.agent.time.sleep", lambda _seconds: None)
    monkeypatch.setattr(
        "thoughtflow.llm_chat.http.client.HTTPConnection",
        FakeConnection,
    )
    monkeypatch.setattr(read_config(), "OLLAMA_HOST", "http://localhost:11434")
    monkeypatch.setattr(read_config(), "OLLAMA_MODEL", "gemma4:e4b")
    selene = Selene(reveal=seen.append)
    assert isinstance(selene.llm, _RevealStreamLLM)
    result = selene.llm.chat(LLM_MESSAGES, tools=None)
    assert result["content"] == "ok"
    assert "".join(seen) == "ok"
    assert selene.llm.eval_count == OLLAMA_PREDICTED_N
    assert selene.llm.eval_duration_ns == OLLAMA_PREDICTED_DURATION_NS


def test_reveal_stream_llm_chat_skips_reveal_for_tool_calls(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    fake = _FakeLLM(chat_message=CHAT_TOOL_MESSAGE)
    seen: list[str] = []
    _FakeWaiting.events = []
    _patch_selene(monkeypatch, fake)
    monkeypatch.setattr("src.core.agents.selene.agent.time.sleep", lambda _seconds: None)
    selene = Selene(reveal=seen.append)
    assert isinstance(selene.llm, _RevealStreamLLM)
    result = selene.llm.chat(LLM_MESSAGES, tools=[{"type": "function"}])
    assert result["tool_calls"]
    assert seen == []
    assert _FakeWaiting.events == ["start", "stop"]


def test_reveal_stream_llm_uses_nonstream_when_tools_present(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    fake = _FakeLLM(tool_text=TOOL_CALL_JSON)
    seen: list[str] = []
    _FakeWaiting.events = []
    _patch_selene(monkeypatch, fake)
    monkeypatch.setattr("src.core.agents.selene.agent.time.sleep", lambda _seconds: None)
    selene = Selene(reveal=seen.append)
    assert isinstance(selene.llm, _RevealStreamLLM)
    result = selene.llm.call(LLM_MESSAGES, TOOL_SCHEMA_PARAMS)
    assert result == [TOOL_CALL_JSON]
    assert fake.streamed == [False]
    assert seen == []


def test_selene_wraps_llm_and_keeps_agent_config(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    fake = _FakeLLM()
    _patch_selene(monkeypatch, fake)

    def ping_fn(**_arguments: object) -> str:
        return "ok"

    tool = TOOL(PING_TOOL_NAME, PING_TOOL_DESCRIPTION, PING_TOOL_PARAMETERS, ping_fn)
    monkeypatch.setattr("src.core.agents.selene.agent.get_tool_list", lambda: [tool])
    selene = Selene(reveal=lambda _character: None)
    assert isinstance(selene.llm, _RevealStreamLLM)
    assert selene.llm._llm is fake
    assert selene.max_iterations == 5
    assert selene.tools == [tool]
    assert selene._tool_map[PING_TOOL_NAME] is tool


def test_selene_injects_default_tool_list(monkeypatch: pytest.MonkeyPatch) -> None:
    fake = _FakeLLM()
    _patch_selene(monkeypatch, fake)

    def ping_fn(**_arguments: object) -> str:
        return "ok"

    tool = TOOL(PING_TOOL_NAME, PING_TOOL_DESCRIPTION, PING_TOOL_PARAMETERS, ping_fn)
    monkeypatch.setattr("src.core.agents.selene.agent.get_tool_list", lambda: [tool])
    selene = Selene(reveal=lambda _character: None)
    assert selene.tools == [tool]
    assert selene._tool_map[PING_TOOL_NAME] is tool


def test_selene_message_builders_inject_iteration_count(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from thoughtflow import MEMORY

    fake = _FakeLLM()
    _patch_selene(monkeypatch, fake)
    monkeypatch.setattr(
        "src.core.agents.selene.agent.load_agent_prompt",
        lambda _name: "Current Iteration: {{iteration_count}}",
    )
    selene = Selene(reveal=lambda _character: None)
    memory = MEMORY()
    memory.add_msg("user", USER_PROMPT)
    selene.iteration_count = 2
    text_messages = selene._build_messages(memory)
    native_messages = selene._native_messages(memory)
    assert text_messages[0]["content"] == "Current Iteration: 2"
    assert native_messages[0]["content"] == "Current Iteration: 2"
    selene.iteration_count = selene.max_iterations
    assert selene._build_messages(memory)[0]["content"] == "Current Iteration: FINAL"
    assert selene._native_messages(memory)[0]["content"] == "Current Iteration: FINAL"


def test_selene_omits_tools_on_final_iteration(monkeypatch: pytest.MonkeyPatch) -> None:
    fake = _FakeLLM()
    _patch_selene(monkeypatch, fake)

    def ping_fn(**_arguments: object) -> str:
        return "ok"

    tool = TOOL(PING_TOOL_NAME, PING_TOOL_DESCRIPTION, PING_TOOL_PARAMETERS, ping_fn)
    monkeypatch.setattr("src.core.agents.selene.agent.get_tool_list", lambda: [tool])
    selene = Selene(reveal=lambda _character: None)
    selene.iteration_count = 1
    assert "tools" in selene._build_params()
    assert list(selene.tools) == [tool]
    selene.iteration_count = selene.max_iterations
    assert selene._build_params() == {}
    assert list(selene.tools) == []
    assert selene._tool_map[PING_TOOL_NAME] is tool


def test_selene_ignores_tool_call_text_on_final_iteration(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    fake = _FakeLLM()
    _patch_selene(monkeypatch, fake)

    def ping_fn(**_arguments: object) -> str:
        return "ok"

    tool = TOOL(PING_TOOL_NAME, PING_TOOL_DESCRIPTION, PING_TOOL_PARAMETERS, ping_fn)
    monkeypatch.setattr("src.core.agents.selene.agent.get_tool_list", lambda: [tool])
    selene = Selene(reveal=lambda _character: None)
    selene.iteration_count = 1
    assert selene._parse_tool_calls(TOOL_CALL_JSON)
    selene.iteration_count = selene.max_iterations
    assert selene._parse_tool_calls(TOOL_CALL_JSON) == []


def test_selene_blocks_duplicate_tool_calls_with_same_arguments(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    fake = _FakeLLM()
    _patch_selene(monkeypatch, fake)
    calls: list[dict[str, object]] = []

    def ping_fn(**arguments: object) -> str:
        calls.append(dict(arguments))
        return "ok"

    tool = TOOL(PING_TOOL_NAME, PING_TOOL_DESCRIPTION, PING_TOOL_PARAMETERS, ping_fn)
    monkeypatch.setattr("src.core.agents.selene.agent.get_tool_list", lambda: [tool])
    selene = Selene(reveal=lambda _character: None)
    first = selene._execute_tool(PING_TOOL_NAME, dict(PING_TOOL_ARGUMENTS))
    second = selene._execute_tool(PING_TOOL_NAME, dict(PING_TOOL_ARGUMENTS))
    assert first == "ok"
    assert second == DUPLICATE_TOOL_CALL_MESSAGE
    assert calls == [PING_TOOL_ARGUMENTS]


def test_selene_blocks_duplicate_tool_calls_when_omitted_args_match_defaults(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    fake = _FakeLLM()
    _patch_selene(monkeypatch, fake)
    calls: list[dict[str, object]] = []

    def ping_fn(**arguments: object) -> str:
        calls.append(dict(arguments))
        return "ok"

    tool = TOOL(PING_TOOL_NAME, PING_TOOL_DESCRIPTION, PING_TOOL_PARAMETERS, ping_fn)
    monkeypatch.setattr("src.core.agents.selene.agent.get_tool_list", lambda: [tool])
    selene = Selene(reveal=lambda _character: None)
    first = selene._execute_tool(PING_TOOL_NAME, dict(PING_TOOL_ARGUMENTS_WITH_DEFAULTS))
    second = selene._execute_tool(PING_TOOL_NAME, dict(PING_TOOL_ARGUMENTS))
    assert first == "ok"
    assert second == DUPLICATE_TOOL_CALL_MESSAGE
    assert calls == [PING_TOOL_ARGUMENTS_WITH_DEFAULTS]


def test_selene_allows_same_tool_when_explicit_arg_differs_from_default(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    fake = _FakeLLM()
    _patch_selene(monkeypatch, fake)
    calls: list[dict[str, object]] = []

    def ping_fn(**arguments: object) -> str:
        calls.append(dict(arguments))
        return "ok"

    tool = TOOL(PING_TOOL_NAME, PING_TOOL_DESCRIPTION, PING_TOOL_PARAMETERS, ping_fn)
    monkeypatch.setattr("src.core.agents.selene.agent.get_tool_list", lambda: [tool])
    selene = Selene(reveal=lambda _character: None)
    assert selene._execute_tool(PING_TOOL_NAME, dict(PING_TOOL_ARGUMENTS)) == "ok"
    assert selene._execute_tool(PING_TOOL_NAME, {"query": "Tavily", "max_results": 3}) == "ok"
    assert calls == [PING_TOOL_ARGUMENTS, {"query": "Tavily", "max_results": 3}]


def test_selene_allows_same_tool_with_different_arguments(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    fake = _FakeLLM()
    _patch_selene(monkeypatch, fake)
    calls: list[dict[str, object]] = []

    def ping_fn(**arguments: object) -> str:
        calls.append(dict(arguments))
        return "ok"

    tool = TOOL(PING_TOOL_NAME, PING_TOOL_DESCRIPTION, PING_TOOL_PARAMETERS, ping_fn)
    monkeypatch.setattr("src.core.agents.selene.agent.get_tool_list", lambda: [tool])
    selene = Selene(reveal=lambda _character: None)
    assert selene._execute_tool(PING_TOOL_NAME, {"query": "one"}) == "ok"
    assert selene._execute_tool(PING_TOOL_NAME, {"query": "two"}) == "ok"
    assert calls == [{"query": "one"}, {"query": "two"}]


def test_selene_clears_duplicate_tool_guard_each_run(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from thoughtflow import MEMORY

    fake = _FakeLLM()
    _patch_selene(monkeypatch, fake)
    calls: list[dict[str, object]] = []

    def ping_fn(**arguments: object) -> str:
        calls.append(dict(arguments))
        return "ok"

    tool = TOOL(PING_TOOL_NAME, PING_TOOL_DESCRIPTION, PING_TOOL_PARAMETERS, ping_fn)
    monkeypatch.setattr("src.core.agents.selene.agent.get_tool_list", lambda: [tool])
    selene = Selene(reveal=lambda _character: None)
    assert selene._execute_tool(PING_TOOL_NAME, dict(PING_TOOL_ARGUMENTS)) == "ok"
    assert (
        selene._execute_tool(PING_TOOL_NAME, dict(PING_TOOL_ARGUMENTS))
        == DUPLICATE_TOOL_CALL_MESSAGE
    )
    selene(MEMORY())
    assert selene._execute_tool(PING_TOOL_NAME, dict(PING_TOOL_ARGUMENTS)) == "ok"
    assert calls == [PING_TOOL_ARGUMENTS, PING_TOOL_ARGUMENTS]


def test_selene_disables_tools_after_duplicate_call(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    fake = _FakeLLM()
    _patch_selene(monkeypatch, fake)

    def ping_fn(**_arguments: object) -> str:
        return "ok"

    tool = TOOL(PING_TOOL_NAME, PING_TOOL_DESCRIPTION, PING_TOOL_PARAMETERS, ping_fn)
    monkeypatch.setattr("src.core.agents.selene.agent.get_tool_list", lambda: [tool])
    selene = Selene(reveal=lambda _character: None)
    selene.iteration_count = 1
    assert list(selene.tools) == [tool]
    assert selene._execute_tool(PING_TOOL_NAME, dict(PING_TOOL_ARGUMENTS)) == "ok"
    assert (
        selene._execute_tool(PING_TOOL_NAME, dict(PING_TOOL_ARGUMENTS))
        == DUPLICATE_TOOL_CALL_MESSAGE
    )
    assert selene._forbid_further_tools is True
    assert list(selene.tools) == []
    assert selene._parse_tool_calls(TOOL_CALL_JSON) == []


def test_selene_render_system_prompt_includes_user_context_loader(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    fake = _FakeLLM()
    _patch_selene(monkeypatch, fake)
    values = [USER_CONTEXT_SECTION]
    selene = Selene(
        reveal=lambda _character: None,
        user_context_loader=lambda: values[0],
    )
    prompt = selene._render_system_prompt()
    assert "## Chat Context Provided By User" in prompt
    assert USER_CONTEXT_SECTION in prompt
    values[0] = ""
    assert "## Chat Context Provided By User" not in selene._render_system_prompt()


def test_selene_render_system_prompt_includes_global_user_context(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    fake = _FakeLLM()
    _patch_selene(monkeypatch, fake)

    class _Config:
        GLOBAL_USER_CONTEXT = "Always cite sources"

    monkeypatch.setattr(
        "src.core.agents.selene.agent.get_config",
        lambda: _Config(),
    )
    selene = Selene(reveal=lambda _character: None)
    prompt = selene._render_system_prompt()
    assert "## Global Context Provided By User" in prompt
    assert "Always cite sources" in prompt
