from thoughtflow import MEMORY

from src.core.agents.voice.agent import Voice


def ask(prompt: str) -> None:
    memory = MEMORY()
    memory.add_msg("user", prompt)
    Voice()(memory)
