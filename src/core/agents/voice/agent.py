import time
from collections.abc import Callable

from thoughtflow import MEMORY

from src.cli.waiting import Waiting
from src.core.agents.prompt_utils import load_agent_prompt
from src.core.llm import get_llm

REVEAL_INTERVAL = 0.01


def print_character(character: str) -> None:
    print(character, end="", flush=True)


class Voice:
    def __init__(
        self,
        reveal: Callable[[str], None] | None = None,
        wait: Callable[[str], None] | None = None,
    ):
        self.name = "selene"
        self.reveal = print_character if reveal is None else reveal
        self.wait = wait
        self.ends_line = reveal is None
        self.llm = get_llm()
        self.system_prompt = load_agent_prompt("voice")

    def __call__(self, memory: MEMORY) -> MEMORY:
        prompt = memory.last_user_msg(content_only=True)
        if not prompt:
            raise ValueError("No prompt found to respond to.")
        messages = [{"role": "system", "content": self.system_prompt}, *memory.get_llm_msgs()]
        parts: list[str] = []
        waiter = Waiting(on_frame=self.wait)
        waiter.start()
        try:
            for chunk in self.llm.call(messages, stream=True):
                waiter.stop()
                for character in chunk:
                    self.reveal(character)
                    time.sleep(REVEAL_INTERVAL)
                parts.append(chunk)
        finally:
            waiter.stop()
        if self.ends_line:
            print()
        memory.add_msg("assistant", "".join(parts))
        return memory
