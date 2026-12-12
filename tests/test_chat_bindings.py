from textual.binding import Binding

from src.cli.chat.app import ChatApp


def test_chat_app_lists_session_commands_in_footer_order() -> None:
    bindings = [binding for binding in ChatApp.BINDINGS if isinstance(binding, Binding)]
    descriptions = [binding.description for binding in bindings if binding.show]
    assert descriptions == [
        "Quit",
        "Show Sessions",
        "New Session",
        "Delete Session",
        "Debug Memory",
    ]


def test_footer_shows_session_commands_in_declared_order() -> None:
    import asyncio
    import re

    from textual.widgets import Footer

    from src.cli.chat.app import CommandPrompt

    async def _run() -> list[str]:
        app = ChatApp(watch_css=False)
        async with app.run_test(size=(140, 30)) as pilot:
            await pilot.pause()
            assert isinstance(app.screen.focused, CommandPrompt)
            footer = app.query_one(Footer)
            return [
                str(child.render())
                for child in footer.children
                if "palette" not in str(child.render()).lower()
            ]

    labels = asyncio.run(_run())
    descriptions = [
        re.sub(r"\s+", " ", label).strip().split(" ", 1)[1]
        for label in labels
        if any(
            name in label
            for name in (
                "Quit",
                "Show Sessions",
                "New Session",
                "Delete Session",
                "Debug Memory",
            )
        )
    ]
    assert descriptions == [
        "Quit",
        "Show Sessions",
        "New Session",
        "Delete Session",
        "Debug Memory",
    ]


def test_chat_app_binds_escape_to_quit() -> None:
    bindings = [binding for binding in ChatApp.BINDINGS if isinstance(binding, Binding)]
    escape = [binding for binding in bindings if binding.key == "escape"]
    assert len(escape) == 1
    assert escape[0].action == "quit"
    assert escape[0].description == "Quit"
    assert escape[0].show is True
    assert escape[0].priority is True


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


def test_chat_app_binds_ctrl_y_to_debug_memory() -> None:
    bindings = [binding for binding in ChatApp.BINDINGS if isinstance(binding, Binding)]
    ctrl_y = [binding for binding in bindings if binding.key == "ctrl+y"]
    assert len(ctrl_y) == 1
    assert ctrl_y[0].action == "show_debug_memory"
    assert ctrl_y[0].description == "Debug Memory"
    assert ctrl_y[0].show is True
    assert ctrl_y[0].priority is True


def test_debug_memory_screen_binds_ctrl_y_to_close() -> None:
    from src.cli.chat.app import DebugMemoryScreen

    bindings = [binding for binding in DebugMemoryScreen.BINDINGS if isinstance(binding, Binding)]
    ctrl_y = [binding for binding in bindings if binding.key == "ctrl+y"]
    assert len(ctrl_y) == 1
    assert ctrl_y[0].action == "dismiss"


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
