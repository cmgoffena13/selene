from thoughtflow import MEMORY

from src.core.agents.selene.agent import Selene


def ask(prompt: str) -> None:
    memory = MEMORY()
    memory.add_msg("user", prompt)
    Selene()(memory)
