import time

from thoughtflow import MEMORY

from src.cli.waiting import Waiting
from src.core.agents.prompt_utils import load_agent_prompt
from src.core.llm import get_llm

REVEAL_INTERVAL = 0.01


class Voice:
    def __init__(self):
        self.name = "selene"
        self.llm = get_llm()
        self.system_prompt = load_agent_prompt("voice")

    def __call__(self, memory: MEMORY) -> MEMORY:
        prompt = memory.last_user_msg(content_only=True)
        if not prompt:
            raise ValueError("No prompt found to respond to.")
        messages = [{"role": "system", "content": self.system_prompt}, *memory.get_llm_msgs()]
        parts: list[str] = []
        waiter = Waiting()
        waiter.start()
        try:
            for chunk in self.llm.call(messages, stream=True):
                waiter.stop()
                for character in chunk:
                    print(character, end="", flush=True)
                    time.sleep(REVEAL_INTERVAL)
                parts.append(chunk)
        finally:
            waiter.stop()
        print()
        memory.add_msg("assistant", "".join(parts))
        return memory
