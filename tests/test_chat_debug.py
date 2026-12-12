import json

from thoughtflow import MEMORY

from src.cli.chat.app import format_memory_debug
from tests.fixtures.chat import (
    DEBUG_ASSISTANT_CONTENT,
    DEBUG_TOOL_CALL_ID,
    DEBUG_TOOL_CONTENT,
    DEBUG_TOOL_NAME,
    DEBUG_USER_CONTENT,
)


def test_format_memory_debug_includes_all_roles() -> None:
    memory = MEMORY()
    memory.add_msg("user", DEBUG_USER_CONTENT)
    memory.add_msg(
        "assistant",
        "",
        tool_calls=[
            {
                "id": DEBUG_TOOL_CALL_ID,
                "name": DEBUG_TOOL_NAME,
                "arguments": {"query": "x"},
            }
        ],
    )
    memory.add_msg(
        "tool",
        DEBUG_TOOL_CONTENT,
        tool_call_id=DEBUG_TOOL_CALL_ID,
        name=DEBUG_TOOL_NAME,
    )
    memory.add_msg("assistant", DEBUG_ASSISTANT_CONTENT)
    payload = json.loads(format_memory_debug(memory))
    assert [msg["role"] for msg in payload] == ["user", "assistant", "tool", "assistant"]
    assert payload[0]["content"] == DEBUG_USER_CONTENT
    assert payload[2]["name"] == DEBUG_TOOL_NAME
    assert payload[3]["content"] == DEBUG_ASSISTANT_CONTENT
