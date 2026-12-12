import json
import time
from collections.abc import Callable

from thoughtflow import AGENT, LLM

from src.cli.waiting import Waiting
from src.core.agents.prompt_utils import (
    inject_system_prompt_placeholders,
    load_agent_prompt,
)
from src.core.llm import get_llm
from src.core.tools.list import get_tool_list

REVEAL_INTERVAL = 0.01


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

    def __getattr__(self, name: str) -> object:
        return getattr(self._llm, name)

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

    def _reveal_text(self, text: str) -> None:
        for character in text:
            self.reveal(character)
            time.sleep(REVEAL_INTERVAL)
        if self.ends_line:
            print()

    def _reveal_call(
        self,
        msg_list: list[dict[str, object]],
        params: dict[str, object],
        output_schema: object,
    ) -> list[str]:
        waiter = Waiting(on_frame=self.wait)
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
                if text and not _is_tool_call_text(text):
                    self._reveal_text(text)
            else:
                parts: list[str] = []
                for chunk in self._llm.call(
                    msg_list,
                    params,
                    output_schema=output_schema,
                    stream=True,
                ):
                    waiter.stop()
                    for character in chunk:
                        self.reveal(character)
                        time.sleep(REVEAL_INTERVAL)
                    parts.append(chunk)
                text = "".join(parts)
                if self.ends_line:
                    print()
        finally:
            waiter.stop()
        return [text]


class _FinalAwareTools(list):
    def __init__(self, agent: "Selene", tools: list[object]) -> None:
        super().__init__(tools)
        self._agent = agent

    def __iter__(self):
        empty = self._agent.iteration_count >= self._agent.max_iterations
        return iter(()) if empty else super().__iter__()

    def __len__(self) -> int:
        empty = self._agent.iteration_count >= self._agent.max_iterations
        return 0 if empty else super().__len__()

    def __bool__(self) -> bool:
        return len(self) > 0


class Selene(AGENT):
    def __init__(
        self,
        reveal: Callable[[str], None] | None = None,
        wait: Callable[[str], None] | None = None,
    ):
        self.name = "selene"
        self.reveal = print_character if reveal is None else reveal
        self.wait = wait
        self.ends_line = reveal is None
        self._prompt_template = load_agent_prompt(self.name)
        self.system_prompt = inject_system_prompt_placeholders(
            self._prompt_template,
            iteration_count=0,
        )
        self.max_iterations = 5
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

    def _render_system_prompt(self) -> str:
        return inject_system_prompt_placeholders(
            self._prompt_template,
            iteration_count=self.iteration_count,
            max_iterations=self.max_iterations,
        )

    def _build_messages(self, memory: object) -> list[dict[str, object]]:
        self.system_prompt = self._render_system_prompt()
        return super()._build_messages(memory)

    def _native_messages(self, memory: object) -> list[dict[str, object]]:
        self.system_prompt = self._render_system_prompt()
        return super()._native_messages(memory)

    def _parse_tool_calls(self, response: object) -> list[dict[str, object]]:
        return [] if not self.tools else super()._parse_tool_calls(response)
