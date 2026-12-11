from collections.abc import Mapping

from thoughtflow import LLM

from src.settings import config

type JsonValue = str | int | float | bool | list[JsonValue] | dict[str, JsonValue] | None


def get_llm(
    *,
    json_mode: bool = False,
    output_schema: Mapping[str, JsonValue] | None = None,
) -> LLM:
    ollama_format = output_schema if output_schema is not None else "json" if json_mode else None
    return LLM(
        model_id=f"ollama:{config.OLLAMA_MODEL}",
        ollama_url=config.OLLAMA_HOST,
        format=ollama_format,
    )
