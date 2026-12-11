from textual.binding import Binding

from src.cli.chat.app import ChatApp


def test_chat_app_lists_session_commands_in_footer_order() -> None:
    bindings = [binding for binding in ChatApp.BINDINGS if isinstance(binding, Binding)]
    descriptions = [binding.description for binding in bindings if binding.show]
    assert descriptions == ["Quit", "Show Sessions", "New Session", "Delete Session"]


def test_chat_app_binds_escape_to_quit() -> None:
    bindings = [binding for binding in ChatApp.BINDINGS if isinstance(binding, Binding)]
    escape = [binding for binding in bindings if binding.key == "escape"]
    assert len(escape) == 1
    assert escape[0].action == "quit"
    assert escape[0].description == "Quit"
    assert escape[0].show is True
    assert escape[0].priority is True


def test_chat_app_binds_command_n_to_new_chat() -> None:
    bindings = [binding for binding in ChatApp.BINDINGS if isinstance(binding, Binding)]
    command_n = [binding for binding in bindings if binding.key == "super+n"]
    assert len(command_n) == 1
    assert command_n[0].action == "new_chat"
    assert command_n[0].description == "New Session"
    assert command_n[0].show is True
    assert command_n[0].priority is True
    assert command_n[0].key_display == "cmd+n"


def test_chat_app_binds_command_s_to_show_sessions() -> None:
    bindings = [binding for binding in ChatApp.BINDINGS if isinstance(binding, Binding)]
    command_s = [binding for binding in bindings if binding.key == "super+s"]
    assert len(command_s) == 1
    assert command_s[0].action == "show_sessions"
    assert command_s[0].description == "Show Sessions"
    assert command_s[0].show is True
    assert command_s[0].priority is True
    assert command_s[0].key_display == "cmd+s"


def test_chat_app_binds_command_d_to_delete_session() -> None:
    bindings = [binding for binding in ChatApp.BINDINGS if isinstance(binding, Binding)]
    command_d = [binding for binding in bindings if binding.key == "super+d"]
    assert len(command_d) == 1
    assert command_d[0].action == "delete_session"
    assert command_d[0].description == "Delete Session"
    assert command_d[0].show is True
    assert command_d[0].priority is True
    assert command_d[0].key_display == "cmd+d"
