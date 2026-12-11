from src.cli.waiting import Waiting
from src.core.llm import get_llm


def ask(prompt: str) -> None:
    waiter = Waiting()
    waiter.start()
    try:
        for chunk in get_llm().call([{"role": "user", "content": prompt}], stream=True):
            waiter.stop()
            print(chunk, end="", flush=True)
    finally:
        waiter.stop()
    print()
