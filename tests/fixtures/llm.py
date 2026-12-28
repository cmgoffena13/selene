from src.core.llm import JsonValue

OLLAMA_CHAT_URL = "http://localhost:11434/api/chat"
USER_MESSAGE = "hi"
REPLY = "ok"
STREAM_CHUNKS = ("hel", "lo")
STREAMED_TEXT = "hello\n"
BOOLEAN_THINK_VALUES: list[JsonValue] = [False, True]
LEVEL_THINK_VALUES: list[JsonValue] = ["low", "medium", "high"]
THINK_EFFORT_ON = "high"
THINK_EFFORT_OFF = "none"
OLLAMA_OPENAI_CHAT_PATH = "/v1/chat/completions"
OUTPUT_SCHEMA: dict[str, JsonValue] = {
    "type": "object",
    "properties": {"reply": {"type": "string"}},
    "required": ["reply"],
}
