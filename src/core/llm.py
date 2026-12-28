import urllib.error
import urllib.request
from collections.abc import Mapping

from thoughtflow import LLM

from src.settings import get_config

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


def get_llm(
    *,
    json_mode: bool = False,
    output_schema: Mapping[str, JsonValue] | None = None,
) -> LLM:
    runtime_config = get_config()
    ensure_ollama_reachable(runtime_config.OLLAMA_HOST)
    ollama_format = output_schema if output_schema is not None else "json" if json_mode else None
    return LLM(
        model_id=f"ollama:{runtime_config.OLLAMA_MODEL}",
        ollama_url=runtime_config.OLLAMA_HOST,
        format=ollama_format,
        reasoning_effort=runtime_config.OLLAMA_MODEL_REASONING_EFFORT,
    )
