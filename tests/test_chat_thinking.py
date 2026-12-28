import asyncio
from pathlib import Path

import pytest
from textual.widgets import Select, Static

from src.cli.chat.app import ChatApp, CommandPrompt
from src.core.config import read_config, set_config_value
from src.settings import get_config
from src.utils import get_selene_config_dir, read_json
from tests.fixtures.chat import (
    SESSION_SELECT_ID,
    THINKING_DEFAULT_LABEL,
    THINKING_DEFAULT_VALUE,
    THINKING_HIGH_LABEL,
    THINKING_HIGH_VALUE,
    THINKING_SELECT_ID,
)
from tests.fixtures.llm import THINK_EFFORT_ON


def test_thinking_dropdown_shows_default_when_unset(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("SELENE_CONFIG_DIR", str(tmp_path))
    get_config.cache_clear()

    async def _run() -> tuple[object, str]:
        app = ChatApp(watch_css=False)
        async with app.run_test(size=(140, 30)) as pilot:
            await pilot.pause()
            select = app.query_one(f"#{THINKING_SELECT_ID}", Select)
            label = str(select.query_one("SelectCurrent Static#label", Static).content)
            return select.value, label

    value, label = asyncio.run(_run())
    get_config.cache_clear()
    assert value == THINKING_DEFAULT_VALUE
    assert THINKING_DEFAULT_LABEL in label


def test_thinking_dropdown_selecting_high_writes_config(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("SELENE_CONFIG_DIR", str(tmp_path))
    get_config.cache_clear()

    async def _run() -> None:
        app = ChatApp(watch_css=False)
        async with app.run_test(size=(140, 30)) as pilot:
            await pilot.pause()
            select = app.query_one(f"#{THINKING_SELECT_ID}", Select)
            select.value = THINKING_HIGH_VALUE
            await pilot.pause()

    asyncio.run(_run())
    get_config.cache_clear()
    stored = read_config()
    assert stored.OLLAMA_MODEL_REASONING_EFFORT == THINK_EFFORT_ON


def test_thinking_dropdown_selecting_default_unsets_config(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("SELENE_CONFIG_DIR", str(tmp_path))
    get_config.cache_clear()
    set_config_value("OLLAMA_MODEL_REASONING_EFFORT", THINK_EFFORT_ON)
    get_config.cache_clear()

    async def _run() -> None:
        app = ChatApp(watch_css=False)
        async with app.run_test(size=(140, 30)) as pilot:
            await pilot.pause()
            select = app.query_one(f"#{THINKING_SELECT_ID}", Select)
            select.value = THINKING_DEFAULT_VALUE
            await pilot.pause()

    asyncio.run(_run())
    get_config.cache_clear()
    stored = read_json(get_selene_config_dir() / "config.json")
    assert isinstance(stored, dict)
    assert "OLLAMA_MODEL_REASONING_EFFORT" not in stored
    assert read_config().OLLAMA_MODEL_REASONING_EFFORT is None


def test_thinking_dropdown_rebuilds_agent_llm_effort(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("SELENE_CONFIG_DIR", str(tmp_path))
    get_config.cache_clear()

    async def _run() -> object:
        app = ChatApp(watch_css=False)
        async with app.run_test(size=(140, 30)) as pilot:
            await pilot.pause()
            select = app.query_one(f"#{THINKING_SELECT_ID}", Select)
            select.value = THINKING_HIGH_VALUE
            await pilot.pause()
            return app.chat.agent.llm.default_params.get("reasoning_effort")

    effort = asyncio.run(_run())
    get_config.cache_clear()
    assert effort == THINK_EFFORT_ON


def test_ctrl_t_expands_thinking_dropdown(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("SELENE_CONFIG_DIR", str(tmp_path))
    get_config.cache_clear()

    async def _run() -> tuple[bool, bool]:
        app = ChatApp(watch_css=False)
        async with app.run_test(size=(140, 30)) as pilot:
            await pilot.pause()
            await pilot.press("ctrl+t")
            await pilot.pause()
            select = app.query_one(f"#{THINKING_SELECT_ID}", Select)
            expanded = select.expanded
            await pilot.press("ctrl+t")
            await pilot.pause()
            collapsed = not select.expanded
            prompt_focused = isinstance(app.screen.focused, CommandPrompt)
            return expanded, collapsed and prompt_focused

    expanded, closed = asyncio.run(_run())
    get_config.cache_clear()
    assert expanded is True
    assert closed is True


def test_thinking_dropdown_mount_shows_high_label_from_config(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("SELENE_CONFIG_DIR", str(tmp_path))
    get_config.cache_clear()
    set_config_value("OLLAMA_MODEL_REASONING_EFFORT", THINK_EFFORT_ON)
    get_config.cache_clear()

    async def _run() -> tuple[object, str]:
        app = ChatApp(watch_css=False)
        async with app.run_test(size=(140, 30)) as pilot:
            await pilot.pause()
            select = app.query_one(f"#{THINKING_SELECT_ID}", Select)
            label = str(select.query_one("SelectCurrent Static#label", Static).content)
            return select.value, label

    value, label = asyncio.run(_run())
    get_config.cache_clear()
    assert value == THINKING_HIGH_VALUE
    assert THINKING_HIGH_LABEL in label


def test_thinking_dropdown_enter_returns_focus_to_prompt(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("SELENE_CONFIG_DIR", str(tmp_path))
    get_config.cache_clear()

    async def _run() -> tuple[bool, object]:
        app = ChatApp(watch_css=False)
        async with app.run_test(size=(140, 30)) as pilot:
            await pilot.pause()
            await pilot.press("ctrl+t")
            await pilot.pause()
            await pilot.press("down")
            await pilot.pause()
            await pilot.press("enter")
            await pilot.pause()
            select = app.query_one(f"#{THINKING_SELECT_ID}", Select)
            prompt_focused = isinstance(app.screen.focused, CommandPrompt)
            return prompt_focused, select.value

    prompt_focused, value = asyncio.run(_run())
    get_config.cache_clear()
    assert prompt_focused is True
    assert value == "low"


def test_thinking_dropdown_enter_on_current_value_returns_focus_to_prompt(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("SELENE_CONFIG_DIR", str(tmp_path))
    get_config.cache_clear()

    async def _run() -> bool:
        app = ChatApp(watch_css=False)
        async with app.run_test(size=(140, 30)) as pilot:
            await pilot.pause()
            await pilot.press("ctrl+t")
            await pilot.pause()
            await pilot.press("enter")
            await pilot.pause()
            return isinstance(app.screen.focused, CommandPrompt)

    prompt_focused = asyncio.run(_run())
    get_config.cache_clear()
    assert prompt_focused is True


def test_session_dropdown_keeps_the_row_beside_thinking(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("SELENE_CONFIG_DIR", str(tmp_path))
    get_config.cache_clear()

    async def _run() -> tuple[int, int, int]:
        app = ChatApp(watch_css=False)
        async with app.run_test(size=(140, 30)) as pilot:
            await pilot.pause()
            session = app.query_one(f"#{SESSION_SELECT_ID}", Select)
            thinking = app.query_one(f"#{THINKING_SELECT_ID}", Select)
            controls = app.query_one("#session_controls")
            return session.region.width, thinking.region.width, controls.region.width

    session_width, thinking_width, controls_width = asyncio.run(_run())
    get_config.cache_clear()
    assert session_width > thinking_width
    assert thinking_width <= 28
    assert session_width + thinking_width <= controls_width
    assert session_width >= 40
