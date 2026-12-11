from thoughtflow import LLM

from src.settings import config


def get_llm() -> LLM:
    return LLM(model_id=f"ollama:{config.OLLAMA_MODEL}", ollama_url=config.OLLAMA_HOST)
