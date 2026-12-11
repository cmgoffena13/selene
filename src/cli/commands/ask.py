from src.core.llm import get_llm


def ask(prompt: str) -> None:
    for chunk in get_llm().call([{"role": "user", "content": prompt}], stream=True):
        print(chunk, end="", flush=True)
    print()
