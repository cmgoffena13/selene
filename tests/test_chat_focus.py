from src.cli.chat.app import ChatApp


def test_chat_app_focuses_the_prompt_on_open() -> None:
    assert ChatApp.AUTO_FOCUS == "#prompt"
