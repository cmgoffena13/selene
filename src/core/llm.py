import urllib.error
import urllib.request
from collections.abc import Mapping

from pydantic import BaseModel
from thoughtflow import LLM

from src.settings import get_config

type JsonValue = str | int | float | bool | list[JsonValue] | dict[str, JsonValue] | None

OLLAMA_REACHABILITY_TIMEOUT_SECONDS = 2.0
NANOSECONDS_PER_SECOND = 1_000_000_000
NANOSECONDS_PER_MILLISECOND = 1_000_000


class OllamaEvalSample(BaseModel):
    eval_count: int = 0
    eval_duration_ns: int = 0


def ollama_tokens_per_second(eval_count: int, eval_duration_ns: int) -> float:
    rate = 0.0
    if eval_count > 0 and eval_duration_ns > 0:
        rate = eval_count / eval_duration_ns * NANOSECONDS_PER_SECOND
    return rate


def ollama_eval_sample(payload: object) -> OllamaEvalSample:
    eval_count = 0
    eval_duration_ns = 0
    if isinstance(payload, dict):
        timings = payload.get("timings")
        if "eval_duration" in payload or "eval_count" in payload:
            eval_count = int(payload.get("eval_count") or 0)
            eval_duration_ns = int(payload.get("eval_duration") or 0)
        elif isinstance(timings, dict):
            eval_count = int(timings.get("predicted_n") or 0)
            predicted_ms = float(timings.get("predicted_ms") or 0.0)
            eval_duration_ns = int(predicted_ms * NANOSECONDS_PER_MILLISECOND)
    return OllamaEvalSample(eval_count=eval_count, eval_duration_ns=eval_duration_ns)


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
