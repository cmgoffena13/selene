from src.core.llm import JsonValue

OLLAMA_CHAT_URL = "http://localhost:11434/api/chat"
USER_MESSAGE = "hi"
REPLY = "ok"
STREAM_CHUNKS = ("hel", "lo")
STREAMED_TEXT = "hello\n"
THINK_EFFORT_ON = "high"
THINK_EFFORT_MEDIUM = "medium"
THINK_EFFORT_LOW = "low"
THINK_EFFORT_OFF = "none"
OLLAMA_OPENAI_CHAT_PATH = "/v1/chat/completions"
OLLAMA_EVAL_COUNT = 18
OLLAMA_EVAL_DURATION_NS = 52_479_709
OLLAMA_EVAL_TOKENS_PER_SECOND = 18 / 52_479_709 * 1_000_000_000
OLLAMA_PREDICTED_N = 3
OLLAMA_PREDICTED_MS = 250
OLLAMA_PREDICTED_DURATION_NS = 250_000_000
OLLAMA_STREAM_SSE = (
    'data: {"choices":[{"delta":{"content":"ok"},"finish_reason":null}]}\n\n'
    'data: {"choices":[{"delta":{},"finish_reason":"stop"}]}\n\n'
    "data: "
    '{"choices":[],"usage":{"prompt_tokens":11,"completion_tokens":3,"total_tokens":14},'
    '"timings":{"prompt_n":11,"prompt_ms":0,"predicted_n":3,"predicted_ms":250,'
    '"predicted_per_second":12.0}}\n\n'
    "data: [DONE]\n\n"
)
OLLAMA_STREAM_TIMINGS_CHUNK: dict[str, object] = {
    "choices": [],
    "usage": {
        "prompt_tokens": 11,
        "completion_tokens": 3,
        "total_tokens": 14,
    },
    "timings": {
        "prompt_n": 11,
        "prompt_ms": 0,
        "predicted_n": 3,
        "predicted_ms": 250,
        "predicted_per_second": 12.0,
    },
}
OLLAMA_NATIVE_EVAL_RESPONSE: dict[str, object] = {
    "eval_count": 18,
    "eval_duration": 52_479_709,
    "prompt_eval_count": 11,
    "prompt_eval_duration": 13_074_791,
}
OUTPUT_SCHEMA: dict[str, JsonValue] = {
    "type": "object",
    "properties": {"reply": {"type": "string"}},
    "required": ["reply"],
}
