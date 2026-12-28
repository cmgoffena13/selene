import json
import threading
import time
from collections.abc import Callable, Iterable

import orjson
import thoughtflow.llm as thoughtflow_llm
from thoughtflow import AGENT, LLM

from src.cli.waiting import Waiting
from src.core.agents.prompt_utils import (
    inject_system_prompt_placeholders,
    load_agent_prompt,
)
from src.core.llm import get_llm, ollama_eval_sample
from src.core.tools.list import get_tool_list
from src.settings import get_config

REVEAL_INTERVAL = 0.01
DUPLICATE_TOOL_CALL_MESSAGE = (
    "Duplicate tool call blocked. Use the previous result; "
    "do not repeat the same tool with the same arguments."
)
_ORIGINAL_ITER_STREAM_CHUNKS = thoughtflow_llm.iter_stream_chunks


class _EvalCaptureState:
    def __init__(self) -> None:
        self.sink: object | None = None
        self.installed = False


_EVAL_CAPTURE = _EvalCaptureState()


def _capturing_iter_stream_chunks(response: object) -> Iterable[object]:
    for chunk in _ORIGINAL_ITER_STREAM_CHUNKS(response):
        sink = _EVAL_CAPTURE.sink
        if isinstance(sink, _RevealStreamLLM):
            sink.record_eval_chunk(chunk)
        yield chunk


def install_ollama_eval_capture() -> None:
    if not _EVAL_CAPTURE.installed:
        vars(thoughtflow_llm)["iter_stream_chunks"] = _capturing_iter_stream_chunks
        _EVAL_CAPTURE.installed = True


def _chat_stream_message(events: object) -> dict[str, object]:
    message: dict[str, object] = {"role": "assistant", "content": "", "tool_calls": []}
    if isinstance(events, Iterable) and not isinstance(events, (str, bytes, dict)):
        for event in events:
            if isinstance(event, dict) and event.get("type") == "done":
                done_message = event.get("message")
                if isinstance(done_message, dict):
                    message = done_message
    return message


def _normalized_tool_arguments(arguments: object, parameters: object) -> object:
    result: object
    if not isinstance(arguments, dict) or not isinstance(parameters, dict):
        result = arguments
    else:
        props = parameters.get("properties")
        if not isinstance(props, dict):
            result = arguments
        else:
            merged = dict(arguments)
            for name, schema in props.items():
                if name not in merged and isinstance(schema, dict) and "default" in schema:
                    merged[name] = schema["default"]
            result = merged
    return result


def _tool_call_fingerprint(tool_name: str, arguments: object, parameters: object = None) -> bytes:
    normalized = _normalized_tool_arguments(arguments, parameters)
    payload = normalized if isinstance(normalized, dict) else {"_": normalized}
    return orjson.dumps(
        {"name": tool_name, "arguments": payload},
        option=orjson.OPT_SORT_KEYS,
    )


def print_character(character: str) -> None:
    print(character, end="", flush=True)


def _is_tool_call_text(text: str) -> bool:
    data: object | None
    try:
        data = json.loads(text)
    except (TypeError, ValueError, json.JSONDecodeError):
        data = None
    return isinstance(data, dict) and (
        "tool_calls" in data or "tool_call" in data or ("name" in data and "arguments" in data)
    )


class _RevealStreamLLM:
    def __init__(
        self,
        llm: LLM,
        *,
        reveal: Callable[[str], None],
        wait: Callable[[str], None] | None,
        ends_line: bool,
    ) -> None:
        self._llm = llm
        self.reveal = reveal
        self.wait = wait
        self.ends_line = ends_line
        self.cancel_event: threading.Event | None = None
        self.eval_count = 0
        self.eval_duration_ns = 0
        self.last_eval_count = 0
        self.last_eval_duration_ns = 0
        install_ollama_eval_capture()

    def record_eval_chunk(self, chunk: object) -> None:
        sample = ollama_eval_sample(chunk)
        self.eval_count += sample.eval_count
        self.eval_duration_ns += sample.eval_duration_ns
        self.last_eval_count += sample.eval_count
        self.last_eval_duration_ns += sample.eval_duration_ns

    def __getattr__(self, name: str) -> object:
        return getattr(self._llm, name)

    def _active_cancel(self, cancel: object = None) -> threading.Event | None:
        result = self.cancel_event
        if result is None and isinstance(cancel, threading.Event):
            result = cancel
        return result

    def _is_cancelled(self, cancel: threading.Event | None = None) -> bool:
        active = self.cancel_event if cancel is None else cancel
        return active is not None and active.is_set()

    def call(
        self,
        msg_list: list[dict[str, object]],
        params: dict[str, object] | None = None,
        output_schema: object = None,
        stream: bool = False,
    ) -> object:
        call_params = {} if params is None else params
        result: object
        if stream:
            result = self._llm.call(
                msg_list,
                call_params,
                output_schema=output_schema,
                stream=True,
            )
        else:
            result = self._reveal_call(msg_list, call_params, output_schema)
        return result

    def chat(
        self,
        messages: list[dict[str, object]],
        tools: object = None,
        params: object = None,
        stream: bool = False,
        cancel: object = None,
    ) -> dict[str, object]:
        del stream
        active_cancel = self._active_cancel(cancel)
        waiter = Waiting(on_frame=self.wait, cancel=active_cancel)
        waiter.start()
        self.last_eval_count = 0
        self.last_eval_duration_ns = 0
        _EVAL_CAPTURE.sink = self
        try:
            raw = self._llm.chat(
                messages,
                tools=tools,
                params=params,
                stream=True,
                cancel=active_cancel,
            )
            message = raw if isinstance(raw, dict) else _chat_stream_message(raw)
        finally:
            _EVAL_CAPTURE.sink = None
            waiter.stop()
        content = ""
        tool_calls: object = []
        finish_reason: object = None
        if isinstance(message, dict):
            raw_content = message.get("content") or ""
            content = raw_content if isinstance(raw_content, str) else str(raw_content)
            tool_calls = message.get("tool_calls") or []
            finish_reason = message.get("finish_reason")
        else:
            message = {"role": "assistant", "content": str(message), "tool_calls": []}
        if (
            content
            and not tool_calls
            and finish_reason != "aborted"
            and not self._is_cancelled(active_cancel)
        ):
            self._reveal_text(content)
        return message

    def _reveal_text(self, text: str) -> None:
        for character in text:
            if self._is_cancelled():
                break
            self.reveal(character)
            time.sleep(REVEAL_INTERVAL)
        if self.ends_line and not self._is_cancelled():
            print()

    def _reveal_call(
        self,
        msg_list: list[dict[str, object]],
        params: dict[str, object],
        output_schema: object,
    ) -> list[str]:
        cancel = self.cancel_event
        waiter = Waiting(on_frame=self.wait, cancel=cancel)
        waiter.start()
        text = ""
        try:
            if params.get("tools"):
                choices = self._llm.call(
                    msg_list,
                    params,
                    output_schema=output_schema,
                    stream=False,
                )
                text = choices[0] if choices else ""
                waiter.stop()
                if text and not _is_tool_call_text(text) and not self._is_cancelled(cancel):
                    self._reveal_text(text)
            else:
                parts: list[str] = []
                for chunk in self._llm.call(
                    msg_list,
                    params,
                    output_schema=output_schema,
                    stream=True,
                ):
                    if self._is_cancelled(cancel):
                        break
                    waiter.stop()
                    for character in chunk:
                        if self._is_cancelled(cancel):
                            break
                        self.reveal(character)
                        time.sleep(REVEAL_INTERVAL)
                    parts.append(chunk)
                text = "".join(parts)
                if self.ends_line and not self._is_cancelled(cancel):
                    print()
        finally:
            waiter.stop()
        return [text]


class _FinalAwareTools(list):
    def __init__(self, agent: "Selene", tools: list[object]) -> None:
        super().__init__(tools)
        self._agent = agent

    def _tools_disabled(self) -> bool:
        return (
            self._agent.iteration_count >= self._agent.max_iterations
            or self._agent._forbid_further_tools
        )

    def __iter__(self):
        return iter(()) if self._tools_disabled() else super().__iter__()

    def __len__(self) -> int:
        return 0 if self._tools_disabled() else super().__len__()

    def __bool__(self) -> bool:
        return len(self) > 0


class Selene(AGENT):
    def __init__(
        self,
        reveal: Callable[[str], None] | None = None,
        wait: Callable[[str], None] | None = None,
        user_context_loader: Callable[[], str] | None = None,
    ):
        self.name = "selene"
        self.reveal = print_character if reveal is None else reveal
        self.wait = wait
        self.user_context_loader = user_context_loader
        self.ends_line = reveal is None
        self._prompt_template = load_agent_prompt(self.name)
        self.system_prompt = inject_system_prompt_placeholders(
            self._prompt_template,
            iteration_count=0,
            global_user_context=self._load_global_user_context(),
            local_user_context=self._load_user_context(),
        )
        self.max_iterations = 5
        self._seen_tool_calls: set[bytes] = set()
        self._forbid_further_tools = False
        llm = get_llm()
        super().__init__(
            name=self.name,
            llm=llm,
            system_prompt=self.system_prompt,
            max_iterations=self.max_iterations,
            tools=get_tool_list(),
        )
        self.tools = _FinalAwareTools(self, list(self.tools))
        self.llm = _RevealStreamLLM(
            llm,
            reveal=self.reveal,
            wait=self.wait,
            ends_line=self.ends_line,
        )

    def _load_user_context(self) -> str:
        return "" if self.user_context_loader is None else self.user_context_loader()

    def _load_global_user_context(self) -> str:
        value = get_config().GLOBAL_USER_CONTEXT
        return "" if value is None else value

    def __call__(self, memory, decision=None):
        self._seen_tool_calls.clear()
        self._forbid_further_tools = False
        return super().__call__(memory, decision=decision)

    def _execute_tool(self, tool_name, arguments, context=None):
        tool = self._tool_map.get(tool_name)
        parameters = getattr(tool, "parameters", None) if tool is not None else None
        key = _tool_call_fingerprint(tool_name, arguments, parameters)
        result: object
        if key in self._seen_tool_calls:
            self._forbid_further_tools = True
            result = DUPLICATE_TOOL_CALL_MESSAGE
        else:
            self._seen_tool_calls.add(key)
            result = super()._execute_tool(tool_name, arguments, context=context)
        return result

    def _render_system_prompt(self) -> str:
        return inject_system_prompt_placeholders(
            self._prompt_template,
            iteration_count=self.iteration_count,
            max_iterations=self.max_iterations,
            global_user_context=self._load_global_user_context(),
            local_user_context=self._load_user_context(),
        )

    def _build_messages(self, memory: object) -> list[dict[str, object]]:
        self.system_prompt = self._render_system_prompt()
        return super()._build_messages(memory)

    def _native_messages(self, memory: object) -> list[dict[str, object]]:
        self.system_prompt = self._render_system_prompt()
        return super()._native_messages(memory)

    def _parse_tool_calls(self, response: object) -> list[dict[str, object]]:
        return [] if not self.tools else super()._parse_tool_calls(response)
