import urllib.error
import urllib.request
from collections.abc import Mapping

import orjson
from thoughtflow import LLM

from src.settings import config

type JsonValue = str | int | float | bool | list[JsonValue] | dict[str, JsonValue] | None

OLLAMA_REACHABILITY_TIMEOUT_SECONDS = 2.0


def _ollama_url(host: str, path: str) -> str:
    url = f"{host.rstrip('/')}{path}"
    if not url.startswith(("http://", "https://")):
        raise ValueError(f"Refusing non-HTTP Ollama host: {url}")
    return url


def ensure_ollama_reachable(
    host: str,
    *,
    timeout: float = OLLAMA_REACHABILITY_TIMEOUT_SECONDS,
) -> None:
    request = urllib.request.Request(_ollama_url(host, "/"))
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            response.read()
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        raise ConnectionError(
            f"Ollama is not reachable at {host.rstrip('/')}. Start the Ollama server and try again."
        ) from exc


def thinking_values(host: str, model: str) -> list[JsonValue]:
    request = urllib.request.Request(
        _ollama_url(host, "/api/show"),
        data=orjson.dumps({"model": model}),
        headers={"Content-Type": "application/json"},
    )
    with urllib.request.urlopen(request) as response:
        payload = orjson.loads(response.read())
    thinking = payload.get("thinking") or {}
    values = thinking.get("values", [])
    return list(values) if isinstance(values, list) else []


def resolve_reasoning_effort(enabled: bool | None, values: list[JsonValue]) -> str | None:
    effort: str | None = None
    if enabled is not None and values:
        effort = "high" if enabled else "none"
    return effort


def get_llm(
    *,
    json_mode: bool = False,
    output_schema: Mapping[str, JsonValue] | None = None,
    think: bool | None = None,
) -> LLM:
    ensure_ollama_reachable(config.OLLAMA_HOST)
    ollama_format = output_schema if output_schema is not None else "json" if json_mode else None
    enabled = config.OLLAMA_THINK if think is None else think
    values: list[JsonValue] = []
    if enabled is not None:
        values = thinking_values(config.OLLAMA_HOST, config.OLLAMA_MODEL)
    reasoning_effort = resolve_reasoning_effort(enabled, values)
    return LLM(
        model_id=f"ollama:{config.OLLAMA_MODEL}",
        ollama_url=config.OLLAMA_HOST,
        format=ollama_format,
        reasoning_effort=reasoning_effort,
    )
