from textual.binding import Binding

from src.cli.chat.app import ChatApp


def test_chat_app_binds_escape_to_quit() -> None:
    bindings = [binding for binding in ChatApp.BINDINGS if isinstance(binding, Binding)]
    escape = [binding for binding in bindings if binding.key == "escape"]
    assert len(escape) == 1
    assert escape[0].action == "quit"
    assert escape[0].description == "Quit"
    assert escape[0].show is True
    assert escape[0].priority is True
