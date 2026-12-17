USER_PROMPT = "hello"
USER_CONTEXT_SECTION = "Prefer short answers about lycans."

STREAM_CHUNKS = ("the night ", "is quiet")
ASSISTANT_REPLY = "the night is quiet"
SYSTEM_PROMPT = "system"
LLM_MESSAGES: list[dict[str, object]] = [
    {"role": "system", "content": SYSTEM_PROMPT},
    {"role": "user", "content": USER_PROMPT},
]
PING_TOOL_NAME = "ping"
PING_TOOL_DESCRIPTION = "Ping"
PING_TOOL_PARAMETERS: dict[str, object] = {
    "type": "object",
    "properties": {
        "query": {"type": "string"},
        "max_results": {"type": "integer", "default": 5},
    },
}
PING_TOOL_ARGUMENTS: dict[str, object] = {"query": "Tavily"}
PING_TOOL_ARGUMENTS_WITH_DEFAULTS: dict[str, object] = {
    "query": "Tavily",
    "max_results": 5,
}
TOOL_CALL_JSON = '{"tool_calls":[{"name":"web_search","arguments":{"query":"RSA"}}]}'
TOOL_SCHEMA_PARAMS: dict[str, object] = {
    "tools": [{"type": "function", "function": {"name": "web_search"}}]
}
CHAT_ASSISTANT_MESSAGE: dict[str, object] = {
    "role": "assistant",
    "content": ASSISTANT_REPLY,
    "tool_calls": [],
}
CHAT_TOOL_MESSAGE: dict[str, object] = {
    "role": "assistant",
    "content": "",
    "tool_calls": [{"id": "call_1", "name": "web_search", "arguments": {"query": "RSA"}}],
}
