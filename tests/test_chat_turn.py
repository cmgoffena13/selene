from thoughtflow import CHAT, MEMORY

from tests.fixtures.selene import ASSISTANT_REPLY, USER_PROMPT


def _reply(memory: MEMORY) -> MEMORY:
    memory.add_msg("assistant", ASSISTANT_REPLY)
    return memory


def test_chat_turn_stores_the_user_line_and_returns_the_reply() -> None:
    chat = CHAT(agent=_reply, memory=MEMORY(), channel="webapp")
    assert chat.turn(USER_PROMPT) == ASSISTANT_REPLY
    assert chat.memory.last_user_msg(content_only=True) == USER_PROMPT
    assert chat.memory.last_asst_msg(content_only=True) == ASSISTANT_REPLY
