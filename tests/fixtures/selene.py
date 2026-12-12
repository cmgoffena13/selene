USER_PROMPT = "hello"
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
    "properties": {},
}
PING_TOOL_ARGUMENTS: dict[str, object] = {"query": "Tavily"}
TOOL_CALL_JSON = '{"tool_calls":[{"name":"web_search","arguments":{"query":"RSA"}}]}'
TOOL_SCHEMA_PARAMS: dict[str, object] = {
    "tools": [{"type": "function", "function": {"name": "web_search"}}]
}
