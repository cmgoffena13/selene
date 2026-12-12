import time
from collections.abc import Callable

from thoughtflow import AGENT, LLM, TOOL

from src.cli.waiting import Waiting
from src.core.agents.prompt_utils import load_agent_prompt
from src.core.llm import get_llm
from src.core.tools.list import get_tool_list

REVEAL_INTERVAL = 0.01


def print_character(character: str) -> None:
    print(character, end="", flush=True)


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

    def _reveal_call(
        self,
        msg_list: list[dict[str, object]],
        params: dict[str, object],
        output_schema: object,
    ) -> list[str]:
        parts: list[str] = []
        waiter = Waiting(on_frame=self.wait)
        waiter.start()
        try:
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
        finally:
            waiter.stop()
        if self.ends_line:
            print()
        return ["".join(parts)]


class Selene(AGENT):
    def __init__(
        self,
        reveal: Callable[[str], None] | None = None,
        wait: Callable[[str], None] | None = None,
        tools: list[TOOL] | None = None,
    ):
        self.name = "selene"
        self.reveal = print_character if reveal is None else reveal
        self.wait = wait
        self.ends_line = reveal is None
        self.system_prompt = load_agent_prompt(self.name)
        self.max_iterations = 5
        llm = get_llm()
        super().__init__(
            name=self.name,
            llm=llm,
            system_prompt=self.system_prompt,
            max_iterations=self.max_iterations,
            tools=tools if tools is not None else get_tool_list(),
        )
        self.llm = _RevealStreamLLM(
            llm,
            reveal=self.reveal,
            wait=self.wait,
            ends_line=self.ends_line,
        )
