import urllib.request
from collections.abc import Mapping

import orjson
from thoughtflow import LLM

from src.settings import config

type JsonValue = str | int | float | bool | list[JsonValue] | dict[str, JsonValue] | None


def thinking_values(host: str, model: str) -> list[JsonValue]:
    url = f"{host.rstrip('/')}/api/show"
    if not url.startswith(("http://", "https://")):
        raise ValueError(f"Refusing non-HTTP Ollama host: {url}")
    request = urllib.request.Request(
        url,
        data=orjson.dumps({"model": model}),
        headers={"Content-Type": "application/json"},
    )
    with urllib.request.urlopen(request) as response:
        payload = orjson.loads(response.read())
    thinking = payload.get("thinking") or {}
    values = thinking.get("values", [])
    return list(values) if isinstance(values, list) else []


def resolve_think(enabled: bool, values: list[JsonValue]) -> bool | str:
    resolved: bool | str = "high" if enabled and True not in values else enabled
    return resolved


def get_llm(
    *,
    json_mode: bool = False,
    output_schema: Mapping[str, JsonValue] | None = None,
    think: bool | None = None,
) -> LLM:
    ollama_format = output_schema if output_schema is not None else "json" if json_mode else None
    resolved_think = (
        None
        if think is None
        else resolve_think(think, thinking_values(config.OLLAMA_HOST, config.OLLAMA_MODEL))
    )
    return LLM(
        model_id=f"ollama:{config.OLLAMA_MODEL}",
        ollama_url=config.OLLAMA_HOST,
        format=ollama_format,
        think=resolved_think,
    )
