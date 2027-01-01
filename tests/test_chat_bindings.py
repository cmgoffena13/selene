import asyncio

from textual.binding import Binding
from textual.widgets import Static

from src.cli.chat.app import (
    ChatApp,
    CommandPrompt,
    format_binding_key,
    format_command_footer,
)


def test_format_binding_key_uses_compact_tokens() -> None:
    assert format_binding_key("escape") == "esc"
    assert format_binding_key("ctrl+s") == "^s"
    assert format_binding_key("ctrl+n") == "^n"


EXPECTED_FOOTER = (
    "^q: Quit | ^s: Show Sessions | ^n: New Session | "
    "^d: Delete Session | ^e: Effort Level | ^v: View Context"
)


def test_format_command_footer_joins_bindings() -> None:
    bindings = [binding for binding in ChatApp.BINDINGS if isinstance(binding, Binding)]
    assert format_command_footer(bindings) == EXPECTED_FOOTER


def test_chat_app_lists_session_commands_in_footer_order() -> None:
    bindings = [binding for binding in ChatApp.BINDINGS if isinstance(binding, Binding)]
    descriptions = [binding.description for binding in bindings if binding.show]
    assert descriptions == [
        "Quit",
        "Show Sessions",
        "New Session",
        "Delete Session",
        "Effort Level",
        "View Context",
    ]


def test_footer_shows_session_commands_in_declared_order() -> None:
    async def _run() -> str:
        app = ChatApp(watch_css=False)
        async with app.run_test(size=(140, 30)) as pilot:
            await pilot.pause()
            assert isinstance(app.screen.focused, CommandPrompt)
            return str(app.query_one("#command_footer", Static).content)

    assert asyncio.run(_run()) == EXPECTED_FOOTER


def test_command_footer_grows_with_wrapped_content() -> None:
    async def _run() -> tuple[object, object]:
        app = ChatApp(watch_css=False)
        async with app.run_test(size=(140, 30)) as pilot:
            await pilot.pause()
            footer = app.query_one("#command_footer", Static)
            return footer.styles.height, footer.styles.width

    height, width = asyncio.run(_run())
    assert height is not None
    assert width is not None
    assert getattr(height, "is_auto", False) is True
    assert str(width) == "100w"


def test_chat_app_binds_ctrl_q_to_quit() -> None:
    bindings = [binding for binding in ChatApp.BINDINGS if isinstance(binding, Binding)]
    ctrl_q = [binding for binding in bindings if binding.key == "ctrl+q"]
    assert len(ctrl_q) == 1
    assert ctrl_q[0].action == "quit"
    assert ctrl_q[0].description == "Quit"
    assert ctrl_q[0].show is True
    assert ctrl_q[0].priority is True


def test_chat_app_keeps_escape_quit_hidden_from_footer() -> None:
    bindings = [binding for binding in ChatApp.BINDINGS if isinstance(binding, Binding)]
    escape = [binding for binding in bindings if binding.key == "escape"]
    assert len(escape) == 1
    assert escape[0].action == "quit"
    assert escape[0].show is False


def test_chat_app_binds_ctrl_n_to_new_chat() -> None:
    bindings = [binding for binding in ChatApp.BINDINGS if isinstance(binding, Binding)]
    ctrl_n = [binding for binding in bindings if binding.key == "ctrl+n"]
    assert len(ctrl_n) == 1
    assert ctrl_n[0].action == "new_chat"
    assert ctrl_n[0].description == "New Session"
    assert ctrl_n[0].show is True
    assert ctrl_n[0].priority is True


def test_chat_app_binds_ctrl_s_to_show_sessions() -> None:
    bindings = [binding for binding in ChatApp.BINDINGS if isinstance(binding, Binding)]
    ctrl_s = [binding for binding in bindings if binding.key == "ctrl+s"]
    assert len(ctrl_s) == 1
    assert ctrl_s[0].action == "show_sessions"
    assert ctrl_s[0].description == "Show Sessions"
    assert ctrl_s[0].show is True
    assert ctrl_s[0].priority is True


def test_chat_app_binds_ctrl_d_to_delete_session() -> None:
    bindings = [binding for binding in ChatApp.BINDINGS if isinstance(binding, Binding)]
    ctrl_d = [binding for binding in bindings if binding.key == "ctrl+d"]
    assert len(ctrl_d) == 1
    assert ctrl_d[0].action == "delete_session"
    assert ctrl_d[0].description == "Delete Session"
    assert ctrl_d[0].show is True
    assert ctrl_d[0].priority is True


def test_debug_memory_screen_auto_focuses_the_scroll() -> None:
    from src.cli.chat.app import DebugMemoryScreen

    assert DebugMemoryScreen.AUTO_FOCUS == "#debug_memory_scroll"


def test_debug_memory_scroll_moves_multiple_lines_per_key() -> None:
    from src.cli.chat.app import DEBUG_SCROLL_LINES, DebugMemoryScroll

    assert DEBUG_SCROLL_LINES > 1
    assert DebugMemoryScroll.SCROLL_STEP == DEBUG_SCROLL_LINES
    assert "action_scroll_left" in DebugMemoryScroll.__dict__
    assert "action_scroll_right" in DebugMemoryScroll.__dict__


def test_chat_app_binds_ctrl_e_to_effort_level() -> None:
    bindings = [binding for binding in ChatApp.BINDINGS if isinstance(binding, Binding)]
    ctrl_e = [binding for binding in bindings if binding.key == "ctrl+e"]
    assert len(ctrl_e) == 1
    assert ctrl_e[0].action == "show_thinking_mode"
    assert ctrl_e[0].description == "Effort Level"
    assert ctrl_e[0].show is True
    assert ctrl_e[0].priority is True


def test_chat_app_binds_ctrl_v_to_user_context() -> None:
    bindings = [binding for binding in ChatApp.BINDINGS if isinstance(binding, Binding)]
    ctrl_v = [binding for binding in bindings if binding.key == "ctrl+v"]
    assert len(ctrl_v) == 1
    assert ctrl_v[0].action == "show_user_context"
    assert ctrl_v[0].description == "View Context"
    assert ctrl_v[0].show is True
    assert ctrl_v[0].priority is True


def test_chat_app_binds_ctrl_c_to_cancel_response() -> None:
    bindings = [binding for binding in ChatApp.BINDINGS if isinstance(binding, Binding)]
    ctrl_c = [binding for binding in bindings if binding.key == "ctrl+c"]
    assert len(ctrl_c) == 1
    assert ctrl_c[0].action == "cancel_response"
    assert ctrl_c[0].description == "Cancel"
    assert ctrl_c[0].show is False
    assert ctrl_c[0].priority is True


def test_chat_app_binds_ctrl_f_to_find() -> None:
    bindings = [binding for binding in ChatApp.BINDINGS if isinstance(binding, Binding)]
    ctrl_f = [binding for binding in bindings if binding.key == "ctrl+f"]
    assert len(ctrl_f) == 1
    assert ctrl_f[0].action == "toggle_chat_search"
    assert ctrl_f[0].description == "Find"
    assert ctrl_f[0].show is False
    assert ctrl_f[0].priority is True


def test_chat_app_binds_ctrl_y_to_debug_memory() -> None:
    bindings = [binding for binding in ChatApp.BINDINGS if isinstance(binding, Binding)]
    ctrl_y = [binding for binding in bindings if binding.key == "ctrl+y"]
    assert len(ctrl_y) == 1
    assert ctrl_y[0].action == "show_debug_memory"
    assert ctrl_y[0].description == "Debug Memory"
    assert ctrl_y[0].show is False
    assert ctrl_y[0].priority is True


def test_user_context_screen_binds_ctrl_v_to_close() -> None:
    from src.cli.chat.app import UserContextScreen

    bindings = [binding for binding in UserContextScreen.BINDINGS if isinstance(binding, Binding)]
    ctrl_v = [binding for binding in bindings if binding.key == "ctrl+v"]
    assert len(ctrl_v) == 1
    assert ctrl_v[0].action == "dismiss"


def test_show_user_context_toggles_closed_when_already_open() -> None:
    from types import SimpleNamespace
    from typing import cast

    from src.cli.chat.app import UserContextScreen

    pops: list[bool] = []
    pushes: list[object] = []
    app = SimpleNamespace(
        _current_session_path=SimpleNamespace(name="session.json"),
        screen=UserContextScreen("", global_text="", session_filename="session.json"),
        pop_screen=lambda: pops.append(True),
        push_screen=pushes.append,
    )
    ChatApp.action_show_user_context(cast(ChatApp, app))
    assert pops == [True]
    assert pushes == []


def test_show_user_context_opens_when_chat_is_active() -> None:
    from types import SimpleNamespace
    from typing import cast

    from src.cli.chat.app import UserContextScreen

    pushes: list[object] = []
    app = SimpleNamespace(
        _current_session_path=SimpleNamespace(name="session.json"),
        screen=object(),
        push_screen=pushes.append,
    )
    ChatApp.action_show_user_context(cast(ChatApp, app))
    assert len(pushes) == 1
    assert isinstance(pushes[0], UserContextScreen)


def test_debug_memory_screen_binds_ctrl_y_to_close() -> None:
    from src.cli.chat.app import DebugMemoryScreen

    bindings = [binding for binding in DebugMemoryScreen.BINDINGS if isinstance(binding, Binding)]
    ctrl_y = [binding for binding in bindings if binding.key == "ctrl+y"]
    assert len(ctrl_y) == 1
    assert ctrl_y[0].action == "dismiss"


def test_debug_memory_screen_help_matches_footer_format() -> None:
    assert format_command_footer([Binding("ctrl+y", "dismiss", "Exit")]) == "^y: Exit"


def test_show_debug_memory_toggles_closed_when_already_open() -> None:
    from types import SimpleNamespace
    from typing import cast

    from thoughtflow import MEMORY

    from src.cli.chat.app import DebugMemoryScreen

    pops: list[bool] = []
    pushes: list[object] = []
    app = SimpleNamespace(
        chat=SimpleNamespace(memory=MEMORY()),
        screen=DebugMemoryScreen("[]"),
        pop_screen=lambda: pops.append(True),
        push_screen=pushes.append,
    )
    ChatApp.action_show_debug_memory(cast(ChatApp, app))
    assert pops == [True]
    assert pushes == []


def test_show_debug_memory_opens_when_chat_is_active() -> None:
    from types import SimpleNamespace
    from typing import cast

    from thoughtflow import MEMORY

    from src.cli.chat.app import DebugMemoryScreen

    pushes: list[object] = []
    app = SimpleNamespace(
        chat=SimpleNamespace(memory=MEMORY()),
        screen=object(),
        push_screen=pushes.append,
    )
    ChatApp.action_show_debug_memory(cast(ChatApp, app))
    assert len(pushes) == 1
    assert isinstance(pushes[0], DebugMemoryScreen)
